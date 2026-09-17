"""Aggregating per-comment classifications onto the match clock."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Sequence

from fanpulse.results import Classification
from fanpulse.windows import bucket_of, match_minute


@dataclass(frozen=True)
class Bucket:
    """One window of the match, with what the crowd was feeling in it."""

    minute: int
    count: int
    counts: dict[str, int]
    probability_sums: dict[str, float]

    def share(self, category: str) -> float:
        """Fraction of comments in this window given that label."""
        if not self.count:
            return 0.0
        return self.counts.get(category, 0) / self.count

    def mean_probability(self, category: str) -> float:
        """Average probability of the category across the window.

        Smoother than `share`, because it keeps the model's uncertainty
        instead of collapsing every comment to its top label.
        """
        if not self.count:
            return 0.0
        return self.probability_sums.get(category, 0.0) / self.count


def timeline(
    records: Sequence[Classification], *, kickoff_utc: float, bucket_size: int
) -> list[Bucket]:
    """Group classifications into fixed windows of match time."""
    counts: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    sums: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    totals: dict[int, int] = defaultdict(int)

    for r in records:
        minute = match_minute(r.created_utc, kickoff_utc)
        b = bucket_of(minute, size=bucket_size)
        totals[b] += 1
        counts[b][r.category] += 1
        for category, p in r.probabilities.items():
            sums[b][category] += p

    return [
        Bucket(
            minute=b,
            count=totals[b],
            counts=dict(counts[b]),
            probability_sums=dict(sums[b]),
        )
        for b in sorted(totals)
    ]
