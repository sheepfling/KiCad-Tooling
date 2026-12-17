"""Precision for RC voltage-ratio logarithms across disparate magnitudes."""

from decimal import Context, Decimal

from .decimal_calculation import calculation_context


def rc_log_precision(*voltages: Decimal) -> int:
    """Retain small voltage differences when forming a logarithm argument."""
    exponents = [value.adjusted() for value in voltages if value]
    return 60 + max(exponents) - min(exponents) if exponents else 60


def rc_calculation_context(*voltages: Decimal) -> Context:
    """Use a deterministic context independent of caller rounding and traps."""
    return calculation_context(rc_log_precision(*voltages))
