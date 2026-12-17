"""Shared ideal first-order RC transfer calculation."""

from decimal import Decimal
from fractions import Fraction

# Same precision as the mapped RC corner calculation.
RC_TAU_DECIMAL = Decimal("6.2831853071795864769252867665590057683943387987502")
RC_TAU = Fraction(RC_TAU_DECIMAL)


def rc_transfer_gain_squared(
    series_ohms: Fraction, load_ohms: Fraction, capacitance_pf: Fraction, frequency_hz: float
) -> Fraction:
    """Squared magnitude of the ideal resistively terminated RC transfer function."""
    omega = RC_TAU * Fraction(str(frequency_hz))
    if min(series_ohms, load_ohms, capacitance_pf, omega) <= 0:
        raise ValueError("Invalid RC transfer bounds")
    return 1 / (
        (1 + series_ohms / load_ohms) ** 2 + (omega * capacitance_pf / 10**12 * series_ohms) ** 2
    )
