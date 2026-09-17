"""Turning raw Reddit comment bodies into classifiable text.

State and questions share one request's token budget, so a handful of essay
length comments would otherwise crowd out the rest of the batch.
"""

from __future__ import annotations

import re

MAX_CHARS = 400

_PLACEHOLDERS = {"[deleted]", "[removed]"}
_WHITESPACE = re.compile(r"\s+")


def is_usable(body: str) -> bool:
    """Whether a comment body carries any reaction worth classifying."""
    stripped = body.strip()
    return bool(stripped) and stripped not in _PLACEHOLDERS


def prepare(body: str) -> str:
    """Normalise a comment body to a single bounded line."""
    return _WHITESPACE.sub(" ", body).strip()[:MAX_CHARS]
