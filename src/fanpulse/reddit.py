"""Reddit comment fetching over OAuth.

Tokens come from the authorization-code flow; the refresh token in .env is
exchanged for a short-lived access token on demand.
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Iterator

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
API = "https://oauth.reddit.com"
USER_AGENT = "fanpulse/0.1 by u/timotejjecar123"

# Reddit accepts at most 100 comment ids per morechildren call.
MORECHILDREN_BATCH = 100


class RedditError(RuntimeError):
    pass


@dataclass(frozen=True)
class RawComment:
    """One Reddit comment, reduced to what fanpulse needs."""

    id: str
    body: str
    created_utc: float
    score: int

    @classmethod
    def from_api(cls, d: dict[str, Any]) -> RawComment:
        return cls(
            id=d["id"],
            body=d.get("body", ""),
            created_utc=float(d["created_utc"]),
            score=int(d.get("score", 0)),
        )


def access_token(
    client_id: str | None = None,
    client_secret: str | None = None,
    refresh_token: str | None = None,
) -> str:
    """Exchange the stored refresh token for an access token."""
    client_id = client_id or os.environ["REDDIT_CLIENT_ID"]
    client_secret = client_secret or os.environ["REDDIT_CLIENT_SECRET"]
    refresh_token = refresh_token or os.environ["REDDIT_REFRESH_TOKEN"]

    body = urllib.parse.urlencode(
        {"grant_type": "refresh_token", "refresh_token": refresh_token}
    ).encode()
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST")
    req.add_header("User-Agent", USER_AGENT)
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    req.add_header("Authorization", f"Basic {basic}")

    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "access_token" not in payload:
        raise RedditError(f"no access_token in response: {payload}")
    return payload["access_token"]


class RedditClient:
    def __init__(self, token: str, *, min_interval: float = 0.6) -> None:
        self.token = token
        self.min_interval = min_interval
        self._last = 0.0

    def _throttle(self) -> None:
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()

    def get(self, path: str, **params: Any) -> Any:
        self._throttle()
        url = API + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {self.token}")
        req.add_header("User-Agent", USER_AGENT)
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503) and attempt < 4:
                    time.sleep(2**attempt)
                    continue
                raise
        raise RedditError(f"exhausted retries for {path}")


def collect(children: list[dict[str, Any]]) -> tuple[list[RawComment], list[str]]:
    """Split a comment listing into comments and pending 'more' ids.

    Walks nested replies. Returns (comments, more_ids).
    """
    comments: list[RawComment] = []
    more: list[str] = []
    stack = list(children)
    while stack:
        node = stack.pop()
        kind, data = node.get("kind"), node.get("data", {})
        if kind == "t1":
            if data.get("body"):
                comments.append(RawComment.from_api(data))
            replies = data.get("replies")
            if isinstance(replies, dict):
                stack.extend(replies["data"]["children"])
        elif kind == "more":
            more.extend(data.get("children", []))
    return comments, more


def batched(seq: list[str], size: int) -> Iterator[list[str]]:
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


def fetch_thread(
    client: RedditClient, submission_id: str, *, progress: bool = True
) -> tuple[dict[str, Any], list[RawComment]]:
    """Fetch a submission and walk its full comment tree."""
    listing = client.get(
        f"/comments/{submission_id}", limit=500, sort="old", raw_json=1
    )
    post = listing[0]["data"]["children"][0]["data"]
    comments, pending = collect(listing[1]["data"]["children"])
    seen = {c.id for c in comments}
    calls = 0
    started = time.monotonic()

    while pending:
        chunk, pending = pending[:MORECHILDREN_BATCH], pending[MORECHILDREN_BATCH:]
        payload = client.get(
            "/api/morechildren",
            api_type="json",
            link_id=f"t3_{submission_id}",
            children=",".join(chunk),
            limit_children="false",
            raw_json=1,
        )
        things = payload.get("json", {}).get("data", {}).get("things", [])
        new, more = collect(things)
        for c in new:
            if c.id not in seen:
                seen.add(c.id)
                comments.append(c)
        queued = set(pending)
        pending.extend(m for m in more if m not in seen and m not in queued)
        calls += 1
        if progress:
            rate = len(comments) / max(time.monotonic() - started, 1e-9)
            print(
                f"  call {calls:>4} · {len(comments):>6} comments "
                f"· {len(pending):>6} pending · {rate:5.1f}/s",
                flush=True,
            )

    comments.sort(key=lambda c: c.created_utc)
    return post, comments
