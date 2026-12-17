"""Uniform lower-bound scaling for passive resistor networks."""

from fractions import Fraction


def minimum_network_resistance(
    nominal: Fraction | None, tolerance_fraction: float | None
) -> Fraction | None:
    """Scale equivalent resistance when every resistor has the same lower tolerance."""
    if nominal is None or tolerance_fraction is None:
        return nominal
    return nominal * (1 - Fraction(str(tolerance_fraction)))
