"""Mapping wall-clock comment times onto the match clock."""

from __future__ import annotations


def match_minute(created_utc: float, kickoff_utc: float) -> int:
    """Minutes elapsed since kickoff. Negative before kickoff."""
    return int((created_utc - kickoff_utc) // 60)


def bucket_of(minute: int, *, size: int) -> int:
    """The window a minute belongs to, labelled by its first minute."""
    return (minute // size) * size
