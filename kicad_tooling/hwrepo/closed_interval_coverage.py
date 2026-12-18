"""Determine whether closed intervals cover a requested numeric range."""

from collections.abc import Iterable


def first_interval_gap(
    lower: float, upper: float, intervals: Iterable[tuple[float, float]]
) -> tuple[float, float] | None:
    """Return the first uncovered span, accepting touching interval boundaries."""
    relevant = sorted((a, b) for a, b in intervals if b >= lower and a <= upper)
    if not relevant:
        return lower, upper
    covered = lower
    for start, end in relevant:
        if start > covered:
            return covered, start
        covered = max(covered, end)
        if covered >= upper:
            return None
    return (covered, upper) if covered < upper else None
