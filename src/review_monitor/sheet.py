"""Google Sheet log for reviews. The sheet itself is the state store."""
from __future__ import annotations

from dataclasses import dataclass, field

import gspread
from google.oauth2.credentials import Credentials

from .gbp import Review

REVIEWS_TAB = "Reviews"
SUMMARY_TAB = "Summary"
REVIEW_HEADER = [
    "review_id", "location", "rating", "reviewer", "comment",
    "created", "updated", "reply", "reply_time", "first_seen",
]
SUMMARY_HEADER = ["run_time", "location", "avg_rating", "total_reviews", "unreplied"]
LAST_COL = "J"  # column letter of the last REVIEW_HEADER entry


def review_to_row(review: Review, first_seen: str) -> list:
    return [
        review.review_id, review.location, review.rating if review.rating is not None else "",
        review.reviewer, review.comment, review.created, review.updated,
        review.reply, review.reply_time, first_seen,
    ]


@dataclass
class Diff:
    new_rows: list[list] = field(default_factory=list)
    updated_rows: dict[int, list] = field(default_factory=dict)  # 1-based sheet row -> values


def diff_reviews(existing: list[list[str]], reviews: list[Review], now: str) -> Diff:
    """Compare sheet rows (including header row) against fetched reviews.

    A review is new if its id isn't in the sheet. An existing row is rewritten when the
    review text/rating changed (updated) or the owner reply changed.
    """
    index: dict[str, tuple[int, list[str]]] = {}
    for i, row in enumerate(existing[1:], start=2):
        if row and row[0]:
            index[row[0]] = (i, row + [""] * (len(REVIEW_HEADER) - len(row)))

    diff = Diff()
    seen: set[str] = set()
    for r in reviews:
        if r.review_id in seen:
            continue
        seen.add(r.review_id)
        if r.review_id not in index:
            diff.new_rows.append(review_to_row(r, now))
            continue
        rownum, row = index[r.review_id]
        if (row[6], row[7], row[8]) != (r.updated, r.reply, r.reply_time):
            diff.updated_rows[rownum] = review_to_row(r, row[9] or now)
    return diff


class ReviewSheet:
    def __init__(self, creds: Credentials, sheet_id: str):
        self.book = gspread.authorize(creds).open_by_key(sheet_id)
        self.reviews_ws = self._worksheet(REVIEWS_TAB, REVIEW_HEADER)
        self.summary_ws = self._worksheet(SUMMARY_TAB, SUMMARY_HEADER)

    def _worksheet(self, title: str, header: list[str]) -> gspread.Worksheet:
        try:
            ws = self.book.worksheet(title)
        except gspread.WorksheetNotFound:
            ws = self.book.add_worksheet(title=title, rows=1000, cols=len(header))
        if ws.row_values(1) != header:
            ws.update(range_name="A1", values=[header])
            ws.freeze(rows=1)
        return ws

    def existing_rows(self) -> list[list[str]]:
        return self.reviews_ws.get_all_values()

    def apply(self, diff: Diff) -> None:
        if diff.updated_rows:
            self.reviews_ws.batch_update(
                [
                    {"range": f"A{n}:{LAST_COL}{n}", "values": [row]}
                    for n, row in diff.updated_rows.items()
                ],
                value_input_option="RAW",
            )
        if diff.new_rows:
            self.reviews_ws.append_rows(diff.new_rows, value_input_option="RAW")

    def append_summary(self, rows: list[list]) -> None:
        if rows:
            self.summary_ws.append_rows(rows, value_input_option="RAW")
