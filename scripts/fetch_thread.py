"""Download a Reddit thread to data/raw/<id>.json.

Usage: uv run python scripts/fetch_thread.py <submission_id>
"""

from __future__ import annotations

import json
import pathlib
import sys
import time
from dataclasses import asdict

from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

from fanpulse.reddit import RedditClient, access_token, fetch_thread  # noqa: E402


def main() -> int:
    submission_id = sys.argv[1] if len(sys.argv) > 1 else "uid7i7"
    out_dir = ROOT / "data" / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{submission_id}.json"

    started = time.time()
    client = RedditClient(access_token())
    post, comments = fetch_thread(client, submission_id)
    elapsed = time.time() - started

    out.write_text(
        json.dumps(
            {
                "submission": {
                    "id": post["id"],
                    "title": post["title"],
                    "created_utc": post["created_utc"],
                    "num_comments": post["num_comments"],
                },
                "comments": [asdict(c) for c in comments],
            },
            ensure_ascii=False,
        )
    )
    print(
        f"\nDONE {len(comments)} comments in {elapsed:.0f}s -> {out.relative_to(ROOT)}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
