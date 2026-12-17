"""Precision for RC voltage-ratio logarithms across disparate magnitudes."""

from decimal import ROUND_HALF_EVEN, Context, Decimal


def rc_log_precision(*voltages: Decimal) -> int:
    """Retain small voltage differences when forming a logarithm argument."""
    exponents = [value.adjusted() for value in voltages if value]
    return 60 + max(exponents) - min(exponents) if exponents else 60


def rc_calculation_context(*voltages: Decimal) -> Context:
    """Use a deterministic context independent of caller rounding and traps."""
    return Context(
        prec=rc_log_precision(*voltages),
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        clamp=0,
        traps=[],
    )
