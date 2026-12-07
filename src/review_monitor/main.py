"""Entry point: fetch all GBP reviews and sync them into the Google Sheet."""
from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timezone

from .auth import get_credentials
from .gbp import GbpClient, Review
from .sheet import ReviewSheet, diff_reviews

log = logging.getLogger("review_monitor")


def summarise(location: str, reviews: list[Review], now: str) -> list:
    rated = [r.rating for r in reviews if r.rating]
    avg = round(sum(rated) / len(rated), 2) if rated else ""
    unreplied = sum(1 for r in reviews if not r.reply)
    return [now, location, avg, len(reviews), unreplied]


def run() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    sheet_id = os.environ.get("SHEET_ID")
    if not sheet_id:
        raise RuntimeError("Missing required environment variable: SHEET_ID")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    creds = get_credentials()
    gbp = GbpClient(creds)
    sheet = ReviewSheet(creds, sheet_id)

    all_reviews: list[Review] = []
    summary_rows: list[list] = []
    accounts = gbp.list_accounts()
    log.info("Found %d account(s)", len(accounts))
    for account in accounts:
        locations = gbp.list_locations(account["name"])
        log.info("%s: %d location(s)", account.get("accountName", account["name"]), len(locations))
        for loc in locations:
            reviews = list(gbp.iter_reviews(loc))
            log.info("  %s: %d review(s)", loc.title, len(reviews))
            all_reviews.extend(reviews)
            summary_rows.append(summarise(loc.title, reviews, now))

    diff = diff_reviews(sheet.existing_rows(), all_reviews, now)
    sheet.apply(diff)
    sheet.append_summary(summary_rows)
    log.info(
        "Done: %d reviews fetched, %d new, %d updated",
        len(all_reviews), len(diff.new_rows), len(diff.updated_rows),
    )


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        run()
    except Exception:
        log.exception("Review monitor failed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
