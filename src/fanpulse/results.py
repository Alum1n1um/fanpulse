"""Turning a TypeSafe response back into per-comment records."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from fanpulse.reddit import RawComment

# jev-1.13.0: $42 per billion input tokens. Output tokens are free.
USD_PER_BILLION_INPUT_TOKENS = 42.0


@dataclass(frozen=True)
class Classification:
    comment_id: str
    created_utc: float
    category: str
    confidence: float
    probabilities: dict[str, float]


def records_from(
    answers: Mapping[str, Any], comments: Sequence[RawComment]
) -> list[Classification]:
    """Pair each answer with the comment it was asked about.

    Question ids are positional within the batch (`c0`, `c1`, ...). A comment
    whose answer is missing is dropped rather than shifting the others.
    """
    records = []
    for i, c in enumerate(comments):
        answer = answers.get(f"c{i}")
        if answer is None:
            continue
        records.append(
            Classification(
                comment_id=c.id,
                created_utc=c.created_utc,
                category=answer.choice,
                confidence=answer.confidence,
                probabilities=dict(answer.probabilities),
            )
        )
    return records


def cost_usd(input_tokens: int) -> float:
    return input_tokens * USD_PER_BILLION_INPUT_TOKENS / 1_000_000_000
