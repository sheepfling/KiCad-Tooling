"""Exact project-authored connector contact ratio calculations."""

from fractions import Fraction


def required_return_contacts(signal_count: int, maximum_ratio: float) -> int:
    """Return the minimum integer count satisfying the decimal ratio."""
    if signal_count == 0:
        return 0
    ratio = Fraction(str(maximum_ratio))
    return (signal_count * ratio.denominator + ratio.numerator - 1) // ratio.numerator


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
