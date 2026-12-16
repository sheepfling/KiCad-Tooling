"""Compare authored rating limits using the decimal values supplied by projects."""

from decimal import Decimal
from fractions import Fraction
from math import isfinite


def rating_utilization(
    stress: float, allowance: float, maximum_fraction: float
) -> tuple[float | None, bool]:
    """Return display utilization and an inclusive decimal limit decision."""
    stress_decimal = Decimal(str(stress))
    allowance_decimal = Decimal(str(allowance))
    limit = Decimal(str(maximum_fraction))
    ratio = Fraction(stress_decimal) / Fraction(allowance_decimal)
    try:
        display = float(ratio)
    except OverflowError:
        display = float("inf")
    return (display if isfinite(display) else None), ratio <= Fraction(limit)


def utilization_text(utilization: float | None) -> str:
    """Render a ratio even when it exceeds the finite report number range."""
    return f"{utilization:.6g}" if utilization is not None else "more than the report range"
