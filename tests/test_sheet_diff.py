from review_monitor.gbp import Review
from review_monitor.sheet import REVIEW_HEADER, diff_reviews, review_to_row


def make(rid="r1", updated="2026-01-01T00:00:00Z", reply="", reply_time=""):
    return Review(rid, "Sydney", 5, "Jane", "Great", "2026-01-01T00:00:00Z",
                  updated, reply, reply_time)


def test_new_review_is_appended():
    diff = diff_reviews([REVIEW_HEADER], [make()], "NOW")
    assert diff.new_rows == [review_to_row(make(), "NOW")]
    assert diff.updated_rows == {}


def test_unchanged_review_is_ignored():
    existing = [REVIEW_HEADER, review_to_row(make(), "FIRST")]
    diff = diff_reviews(existing, [make()], "NOW")
    assert diff.new_rows == [] and diff.updated_rows == {}


def test_reply_updates_row_and_keeps_first_seen():
    existing = [REVIEW_HEADER, [str(c) for c in review_to_row(make(), "FIRST")]]
    replied = make(reply="Thanks!", reply_time="2026-01-02T00:00:00Z")
    diff = diff_reviews(existing, [replied], "NOW")
    assert diff.new_rows == []
    assert diff.updated_rows == {2: review_to_row(replied, "FIRST")}


def test_duplicate_ids_in_fetch_are_deduped():
    diff = diff_reviews([REVIEW_HEADER], [make(), make()], "NOW")
    assert len(diff.new_rows) == 1
