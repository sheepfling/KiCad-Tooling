"""Verify native balancing resistance against reviewed effective bounds."""

from fractions import Fraction

from .capacitor_series_models import SeriesCapacitorBalanceResistor
from .rating_utilization import exact_measure
from .resistor_paths import resistance_decimal_ohms


def balance_resistance_matches(resistor: SeriesCapacitorBalanceResistor, value: str) -> bool:
    """Check optional nominal and tolerance bounds against the native value."""
    if resistor.minimum_nominal_ohm is None or resistor.maximum_nominal_ohm is None:
        return True
    nominal = resistance_decimal_ohms(value)
    if nominal is None or not (
        exact_measure(resistor.minimum_nominal_ohm)
        <= nominal
        <= exact_measure(resistor.maximum_nominal_ohm)
    ):
        return False
    if resistor.tolerance_fraction is None:
        return True
    tolerance = exact_measure(resistor.tolerance_fraction)
    exact_nominal = Fraction(nominal)
    return exact_nominal * (1 - tolerance) >= exact_measure(
        resistor.minimum_ohms
    ) and exact_nominal * (1 + tolerance) <= exact_measure(resistor.maximum_ohms)
