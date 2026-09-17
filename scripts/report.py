"""Print the emotional timeline of a classified thread.

Usage: uv run python scripts/report.py [submission_id] [--tag TAG] [--bucket 5]
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fanpulse.results import Classification  # noqa: E402
from fanpulse.timeline import timeline  # noqa: E402

BARS = " ▁▂▃▄▅▆▇█"


def sparkline(values: list[float], lo: float = 0.0, hi: float = 1.0) -> str:
    if hi <= lo:
        return " " * len(values)
    out = []
    for v in values:
        frac = max(0.0, min(1.0, (v - lo) / (hi - lo)))
        out.append(BARS[round(frac * (len(BARS) - 1))])
    return "".join(out)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("submission_id", nargs="?", default="uid7i7")
    p.add_argument("--tag", default=None)
    p.add_argument("--bucket", type=int, default=5)
    args = p.parse_args()

    tag = f"-{args.tag}" if args.tag else ""
    path = ROOT / "data" / "out" / f"{args.submission_id}{tag}.json"
    if not path.exists():
        print(f"missing {path}")
        return 1

    payload = json.loads(path.read_text())
    records = [Classification(**r) for r in payload["records"]]
    buckets = timeline(
        records, kickoff_utc=payload["kickoff_utc"], bucket_size=args.bucket
    )

    stats = payload["stats"]
    print(f"\n{stats['comments']:,} comments · {stats['seconds']:.1f}s · "
          f"{stats['input_tokens']:,} tokens · ${stats['cost_usd']:.4f}\n")

    cats = ["panic", "euphoria", "ref_blame", "abuse", "joke", "tactical"]
    print(f"{'min':>5} {'n':>6}  " + "  ".join(f"{c[:8]:>8}" for c in cats))
    print("-" * (13 + 10 * len(cats)))
    for b in buckets:
        row = "  ".join(f"{b.share(c):>8.2f}" for c in cats)
        print(f"{b.minute:>5} {b.count:>6}  {row}")

    print(f"\ncurves (share per {args.bucket}-minute window)")
    for c in ("panic", "euphoria", "ref_blame"):
        vals = [b.share(c) for b in buckets]
        print(f"  {c:>9}  {sparkline(vals, 0, max(max(vals), 0.01))}")
    print(f"  {'':>9}  " + "".join("|" if b.minute % 15 == 0 else "·" for b in buckets))
    labels = "".join(
        f"{b.minute:<{1}}" if b.minute % 15 else f"{b.minute:<15}"
        for b in buckets
        if b.minute % 15 == 0
    )
    print(f"  {'':>9}  {labels}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
