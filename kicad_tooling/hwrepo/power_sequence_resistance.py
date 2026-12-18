"""Bound reviewed power-good pull-up resistance including optional tolerance."""

from fractions import Fraction

from .power_sequence_bias_models import PowerGoodPullupRequirement


def power_good_resistance_bounds(pullup: PowerGoodPullupRequirement) -> tuple[Fraction, Fraction]:
    """Expand the authored nominal interval by the maximum fractional tolerance."""
    tolerance = Fraction(str(pullup.tolerance_percent or 0)) / 100
    return (
        Fraction(str(pullup.minimum_ohms)) * (1 - tolerance),
        Fraction(str(pullup.maximum_ohms)) * (1 + tolerance),
    )
