"""Compare authored rating limits using the decimal values supplied by projects."""

from decimal import Decimal
from fractions import Fraction
from math import isfinite


def exact_measure(value: float) -> Fraction:
    """Preserve the decimal representation of an authored measurement."""
    return Fraction(Decimal(str(value)))


def rating_utilization(
    stress: float, allowance: float, maximum_fraction: float
) -> tuple[float | None, bool]:
    """Return display utilization and an inclusive decimal limit decision."""
    return fractional_rating_utilization(exact_measure(stress), allowance, maximum_fraction)


def fractional_rating_utilization(
    stress: Fraction, allowance: float, maximum_fraction: float
) -> tuple[float | None, bool]:
    """Compare an exact sum of authored stress values with a rating limit."""
    ratio = stress / Fraction(Decimal(str(allowance)))
    try:
        display = float(ratio)
    except OverflowError:
        display = float("inf")
    return (display if isfinite(display) else None), ratio <= exact_measure(maximum_fraction)


def utilization_text(utilization: float | None) -> str:
    """Render a ratio even when it exceeds the finite report number range."""
    return f"{utilization:.6g}" if utilization is not None else "more than the report range"
