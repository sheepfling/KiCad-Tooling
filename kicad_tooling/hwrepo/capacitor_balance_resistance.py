"""Verify native balancing resistance against reviewed effective bounds."""

from fractions import Fraction
from typing import TYPE_CHECKING

from .rating_utilization import exact_measure
from .resistor_paths import resistance_decimal_ohms

if TYPE_CHECKING:
    from .capacitor_series_models import SeriesCapacitorBalanceResistor


def balance_resistance_matches(resistor: "SeriesCapacitorBalanceResistor", value: str) -> bool:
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


def balance_resistance_scope_feasible(resistor: "SeriesCapacitorBalanceResistor") -> bool:
    """Check whether the nominal interval admits the effective bounds."""
    if (
        resistor.minimum_nominal_ohm is None
        or resistor.maximum_nominal_ohm is None
        or resistor.tolerance_fraction is None
    ):
        return True
    tolerance = exact_measure(resistor.tolerance_fraction)
    return max(
        exact_measure(resistor.minimum_nominal_ohm),
        exact_measure(resistor.minimum_ohms) / (1 - tolerance),
    ) <= min(
        exact_measure(resistor.maximum_nominal_ohm),
        exact_measure(resistor.maximum_ohms) / (1 + tolerance),
    )
