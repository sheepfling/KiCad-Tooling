"""Check whether discharge resistance and tolerance can satisfy the envelope."""

from fractions import Fraction
from typing import TYPE_CHECKING

from .rating_utilization import exact_measure

if TYPE_CHECKING:
    from .capacitor_discharge_time_models import CapacitorDischargeTime


def validate_discharge_resistance_scope(discharge: "CapacitorDischargeTime") -> None:
    """Require a feasible nominal value across the full declared tolerance."""
    resistor = discharge.resistor
    if resistor is None or resistor.tolerance_fraction is None:
        return
    tolerance = exact_measure(resistor.tolerance_fraction)
    upper = exact_measure(discharge.maximum_discharge_resistance_ohm) / (1 + tolerance)
    if resistor.maximum_nominal_ohm is not None:
        upper = min(upper, exact_measure(resistor.maximum_nominal_ohm))
    stress = discharge.stress or discharge.injected_stress
    lower = (
        exact_measure(stress.minimum_resistance_ohm) / (1 - tolerance)
        if stress is not None
        else Fraction(0)
    )
    if resistor.minimum_nominal_ohm is not None:
        lower = max(lower, exact_measure(resistor.minimum_nominal_ohm))
    if lower > upper:
        raise ValueError("Discharge resistance tolerance cannot fit the reviewed bounds")
