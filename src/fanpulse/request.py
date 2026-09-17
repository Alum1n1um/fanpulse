"""Building one TypeSafe request from a batch of comments.

Every question in a request sees the same state and is evaluated in parallel,
so a whole batch of comments is classified in a single call.
"""

from __future__ import annotations

from typing import Any, Iterator, Sequence

from typesafe_sdk import Choice

CATEGORIES: dict[str, str] = {
    "euphoria": "Delight, celebration, or joy at something good happening",
    "panic": "Fear, dread, or despair that things are going badly",
    "ref_blame": "Anger or complaint directed at the referee or officials",
    "tactical": "A substantive point about tactics, selection, or performance",
    "abuse": "Insulting or demeaning a player, manager, fan, or group",
    "joke": "A joke, meme, or banter rather than a genuine reaction",
    "other": "None of the above",
}


def chunks(items: Sequence[Any], size: int) -> Iterator[list[Any]]:
    """Split a sequence into consecutive lists of at most `size`."""
    if size <= 0:
        raise ValueError(f"size must be positive, got {size}")
    for i in range(0, len(items), size):
        yield list(items[i : i + size])


def build_state(texts: Sequence[str], *, context: str) -> dict[str, Any]:
    """The shared state every question in the request will be answered against."""
    return {
        "context": context,
        "comments": [{"id": i, "text": t} for i, t in enumerate(texts)],
    }


def build_questions(count: int) -> dict[str, Choice]:
    """One Choice per comment, each pointing at its comment by path."""
    return {
        f"c{i}": Choice(
            instructions=(
                f"What is the dominant reaction expressed in `comments[{i}].text`?"
            ),
            criteria=CATEGORIES,
        )
        for i in range(count)
    }
