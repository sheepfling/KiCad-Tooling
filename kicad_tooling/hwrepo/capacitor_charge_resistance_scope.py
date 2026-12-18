"""Check whether nominal charge resistance and tolerance can satisfy the envelope."""

from typing import TYPE_CHECKING

from .rating_utilization import exact_measure

if TYPE_CHECKING:
    from .capacitor_rc_charge_models import CapacitorRcCharge


def validate_charge_resistance_scope(charge: "CapacitorRcCharge") -> None:
    """Require at least one nominal value whose full tolerance fits the bounds."""
    resistor = charge.resistor
    if resistor is None or resistor.tolerance_fraction is None:
        return
    tolerance = exact_measure(resistor.tolerance_fraction)
    lower = exact_measure(charge.minimum_series_resistance_ohm) / (1 - tolerance)
    upper = exact_measure(charge.maximum_series_resistance_ohm) / (1 + tolerance)
    if resistor.minimum_nominal_ohm is not None and resistor.maximum_nominal_ohm is not None:
        lower = max(lower, exact_measure(resistor.minimum_nominal_ohm))
        upper = min(upper, exact_measure(resistor.maximum_nominal_ohm))
    if lower > upper:
        raise ValueError(
            "Charge resistance tolerance cannot fit the reviewed nominal and series bounds"
        )
