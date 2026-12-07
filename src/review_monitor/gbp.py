"""Thin client for the Google Business Profile APIs used to read reviews."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Iterator

import requests
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials

log = logging.getLogger(__name__)

ACCOUNTS_URL = "https://mybusinessaccountmanagement.googleapis.com/v1/accounts"
LOCATIONS_URL = "https://mybusinessbusinessinformation.googleapis.com/v1/{account}/locations"
REVIEWS_URL = "https://mybusiness.googleapis.com/v4/{account}/{location}/reviews"

STAR_RATING = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5}
RETRY_STATUSES = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class Location:
    account: str  # "accounts/123"
    name: str  # "locations/456"
    title: str


@dataclass(frozen=True)
class Review:
    review_id: str
    location: str
    rating: int | None
    reviewer: str
    comment: str
    created: str
    updated: str
    reply: str
    reply_time: str


class GbpClient:
    def __init__(self, creds: Credentials, max_retries: int = 5):
        self.session = AuthorizedSession(creds)
        self.max_retries = max_retries

    def _get(self, url: str, params: dict | None = None) -> dict:
        for attempt in range(self.max_retries):
            resp = self.session.get(url, params=params, timeout=30)
            if resp.status_code in RETRY_STATUSES and attempt < self.max_retries - 1:
                wait = 2**attempt
                log.warning("GET %s -> %s, retrying in %ss", url, resp.status_code, wait)
                time.sleep(wait)
                continue
            if not resp.ok:
                raise requests.HTTPError(
                    f"GET {url} failed: {resp.status_code} {resp.text[:500]}", response=resp
                )
            return resp.json()
        raise RuntimeError("unreachable")

    def _paginate(self, url: str, key: str, params: dict | None = None) -> Iterator[dict]:
        params = dict(params or {})
        while True:
            data = self._get(url, params)
            yield from data.get(key, [])
            token = data.get("nextPageToken")
            if not token:
                return
            params["pageToken"] = token

    def list_accounts(self) -> list[dict]:
        return list(self._paginate(ACCOUNTS_URL, "accounts"))

    def list_locations(self, account: str) -> list[Location]:
        url = LOCATIONS_URL.format(account=account)
        params = {"readMask": "name,title", "pageSize": 100}
        return [
            Location(account=account, name=loc["name"], title=loc.get("title", loc["name"]))
            for loc in self._paginate(url, "locations", params)
        ]

    def iter_reviews(self, location: Location) -> Iterator[Review]:
        url = REVIEWS_URL.format(account=location.account, location=location.name)
        for r in self._paginate(url, "reviews", {"pageSize": 50}):
            reply = r.get("reviewReply") or {}
            yield Review(
                review_id=r["reviewId"],
                location=location.title,
                rating=STAR_RATING.get(r.get("starRating", "")),
                reviewer=(r.get("reviewer") or {}).get("displayName", ""),
                comment=r.get("comment", ""),
                created=r.get("createTime", ""),
                updated=r.get("updateTime", ""),
                reply=reply.get("comment", ""),
                reply_time=reply.get("updateTime", ""),
            )
