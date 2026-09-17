"""Classify a cached thread with Jev.

Usage:
  uv run python scripts/classify_thread.py <submission_id> [--from N] [--to N]
                                           [--batch 100] [--concurrency 16]

--from/--to are match minutes, so `--from 80` is the last stretch of the game.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import pathlib
import sys
from dataclasses import asdict

from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
sys.path.insert(0, str(ROOT / "src"))

from fanpulse.classify import classify_all, usable_comments  # noqa: E402
from fanpulse.reddit import RawComment  # noqa: E402
from fanpulse.windows import match_minute  # noqa: E402

# Real Madrid vs Manchester City, 4 May 2022, 21:00 CEST.
DEFAULT_KICKOFF = dt.datetime(2022, 5, 4, 19, 0, tzinfo=dt.UTC).timestamp()
CONTEXT = (
    "Live comments posted by football fans in a Reddit match thread during "
    "the Champions League semi-final second leg between Real Madrid and "
    "Manchester City."
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("submission_id", nargs="?", default="uid7i7")
    p.add_argument("--from", dest="from_minute", type=int, default=None)
    p.add_argument("--to", dest="to_minute", type=int, default=None)
    p.add_argument("--batch", type=int, default=100)
    p.add_argument("--concurrency", type=int, default=16)
    p.add_argument("--kickoff", type=float, default=DEFAULT_KICKOFF)
    p.add_argument("--limit", type=int, default=None, help="cap comments (for trials)")
    p.add_argument("--model", default=None)
    p.add_argument("--tag", default=None, help="suffix for the output filename")
    return p.parse_args()


async def main() -> int:
    args = parse_args()
    raw_path = ROOT / "data" / "raw" / f"{args.submission_id}.json"
    if not raw_path.exists():
        print(f"missing {raw_path}; run scripts/fetch_thread.py first")
        return 1

    payload = json.loads(raw_path.read_text())
    comments = [RawComment(**c) for c in payload["comments"]]
    comments = usable_comments(comments)

    if args.from_minute is not None or args.to_minute is not None:
        lo = args.from_minute if args.from_minute is not None else -10**6
        hi = args.to_minute if args.to_minute is not None else 10**6
        comments = [
            c for c in comments if lo <= match_minute(c.created_utc, args.kickoff) <= hi
        ]
    if args.limit:
        comments = comments[: args.limit]

    print(f"thread : {payload['submission']['title'][:70]}")
    print(f"window : {args.from_minute}..{args.to_minute}  ->  {len(comments)} comments")
    print(f"batches: {args.batch}/request, concurrency {args.concurrency}\n")

    def progress(stats):
        print(
            f"  {stats.batches:>4} batches · {stats.input_tokens:>9,} tok "
            f"· ${stats.cost:.4f}",
            end="\r",
            flush=True,
        )

    records, stats = await classify_all(
        comments,
        context=CONTEXT,
        api_key=os.environ["TYPESAFE_API_KEY"],
        batch_size=args.batch,
        concurrency=args.concurrency,
        model=args.model,
        on_progress=progress,
    )

    out_dir = ROOT / "data" / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = f"-{args.tag}" if args.tag else ""
    out = out_dir / f"{args.submission_id}{tag}.json"
    out.write_text(
        json.dumps(
            {
                "submission_id": args.submission_id,
                "kickoff_utc": args.kickoff,
                "stats": {
                    "comments": len(records),
                    "batches": stats.batches,
                    "failed_batches": stats.failed_batches,
                    "input_tokens": stats.input_tokens,
                    "output_tokens": stats.output_tokens,
                    "seconds": stats.seconds,
                    "cost_usd": stats.cost,
                },
                "records": [asdict(r) for r in records],
            },
            ensure_ascii=False,
        )
    )

    rate = len(records) / stats.seconds if stats.seconds else 0
    print("\n" + "=" * 62)
    print(f"  {len(records):,} comments classified")
    print(f"  {stats.seconds:.1f} seconds  ({rate:,.0f} comments/sec)")
    print(f"  {stats.input_tokens:,} input tokens")
    print(f"  ${stats.cost:.4f}")
    if stats.failed_batches:
        print(f"  !! {stats.failed_batches} failed batches")
        for e in stats.errors[:3]:
            print(f"     {e[:100]}")
    print("=" * 62)
    print(f"-> {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
