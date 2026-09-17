"""Running a whole thread of comments through Jev.

Each request carries one batch of comments as shared state plus one question
per comment. Questions inside a request are evaluated in parallel by the
model; batches are issued concurrently by us.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

from typesafe_sdk import AsyncTypeSafeClient, RetryPolicy

from fanpulse.prepare import is_usable, prepare
from fanpulse.reddit import RawComment
from fanpulse.request import build_questions, build_state, chunks
from fanpulse.results import Classification, cost_usd, records_from

DEFAULT_BATCH_SIZE = 100

# The binding rate limit is tokens per second, not requests per minute: a full
# batch is ~22k tokens and the ceiling is 250k/s, so roughly 11 batches/sec.
# Concurrency above ~12 spends the run getting 429s instead of answers.
DEFAULT_CONCURRENCY = 10

PATIENT_RETRY = RetryPolicy(
    max_retries=8,
    backoff_initial=1.0,
    backoff_max=20.0,
    timeout=180.0,
)


@dataclass
class RunStats:
    batches: int = 0
    failed_batches: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    errors: list[str] = field(default_factory=list)

    @property
    def cost(self) -> float:
        return cost_usd(self.input_tokens)


def usable_comments(comments: list[RawComment]) -> list[RawComment]:
    return [c for c in comments if is_usable(c.body)]


async def _classify_batch(
    client: AsyncTypeSafeClient,
    batch: list[RawComment],
    *,
    context: str,
    stats: RunStats,
    semaphore: asyncio.Semaphore,
    on_progress=None,
) -> list[Classification]:
    async with semaphore:
        state = build_state([prepare(c.body) for c in batch], context=context)
        questions = build_questions(len(batch))
        try:
            response = await client.system_one(
                state=state, questions=questions, retry=PATIENT_RETRY
            )
        except Exception as exc:  # noqa: BLE001 - one bad batch must not kill the run
            stats.failed_batches += 1
            stats.errors.append(f"{type(exc).__name__}: {exc}")
            return []
        stats.batches += 1
        stats.input_tokens += response.usage.input_tokens
        stats.output_tokens += response.usage.output_tokens
        if on_progress:
            on_progress(stats)
        return records_from(response.answers, batch)


async def classify_all(
    comments: list[RawComment],
    *,
    context: str,
    api_key: str,
    batch_size: int = DEFAULT_BATCH_SIZE,
    concurrency: int = DEFAULT_CONCURRENCY,
    model: str | None = None,
    on_progress=None,
) -> tuple[list[Classification], RunStats]:
    """Classify every comment, returning records and run statistics."""
    stats = RunStats()
    batches = list(chunks(comments, batch_size))
    semaphore = asyncio.Semaphore(concurrency)

    started = time.perf_counter()
    async with AsyncTypeSafeClient(api_key=api_key, model=model) as client:
        results = await asyncio.gather(
            *(
                _classify_batch(
                    client,
                    b,
                    context=context,
                    stats=stats,
                    semaphore=semaphore,
                    on_progress=on_progress,
                )
                for b in batches
            )
        )
    stats.seconds = time.perf_counter() - started

    records = [r for batch in results for r in batch]
    records.sort(key=lambda r: r.created_utc)
    return records, stats
