"""Precision for RC voltage-ratio logarithms across disparate magnitudes."""

from decimal import Decimal


def rc_log_precision(*voltages: Decimal) -> int:
    """Retain small voltage differences when forming a logarithm argument."""
    exponents = [value.adjusted() for value in voltages if value]
    return 60 + max(exponents) - min(exponents) if exponents else 60
