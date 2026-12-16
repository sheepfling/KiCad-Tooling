"""Compare authored rating limits using the decimal values supplied by projects."""

from decimal import Decimal


def rating_utilization(
    stress: float, allowance: float, maximum_fraction: float
) -> tuple[float, bool]:
    """Return display utilization and an inclusive decimal limit decision."""
    stress_decimal = Decimal(str(stress))
    allowance_decimal = Decimal(str(allowance))
    limit = Decimal(str(maximum_fraction))
    return float(stress_decimal / allowance_decimal), stress_decimal <= allowance_decimal * limit
