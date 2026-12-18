"""Exact project-authored connector contact ratio calculations."""

from fractions import Fraction


def required_return_contacts(signal_count: int, maximum_ratio: float) -> int:
    """Return the minimum integer count satisfying the decimal ratio."""
    if signal_count == 0:
        return 0
    ratio = Fraction(str(maximum_ratio))
    return (signal_count * ratio.denominator + ratio.numerator - 1) // ratio.numerator


def return_ratio_count(mapped_count: int, connected_count: int, require_connected: bool) -> int:
    """Select the reviewed denominator without changing the mapped inventory."""
    return connected_count if require_connected else mapped_count


def signal_to_return_ratio(signal_count: int, return_count: int) -> float | None:
    """Return the display ratio, leaving a zero denominator undefined."""
    return signal_count / return_count if return_count else None


def qualifying_return_count(
    memberships: tuple[tuple[str, tuple[str, ...]], ...],
    allowed_nets: tuple[str, ...],
    require_common: bool,
) -> int:
    """Count eligible returns, optionally within the largest single net."""
    counts = [
        len(set(pins)) for net, pins in memberships if not allowed_nets or net in allowed_nets
    ]
    return max(counts, default=0) if require_common else sum(counts)


def connected_return_minimum_failed(
    minimum: int | None,
    matching_count: int,
    memberships: tuple[tuple[str, tuple[str, ...]], ...],
    allowed_nets: tuple[str, ...],
    require_common: bool,
) -> bool:
    """Check an authored connected-return minimum against eligible contacts."""
    if minimum is None:
        return False
    count = (
        qualifying_return_count(memberships, allowed_nets, True)
        if require_common
        else matching_count
    )
    return count < minimum
