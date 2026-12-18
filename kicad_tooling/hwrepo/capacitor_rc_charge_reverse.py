"""Screen reverse current into a charge source from a precharged capacitor."""

from math import isfinite

from .capacitor_rc_charge_models import CapacitorRcCharge
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def charge_reverse_current_check(
    charge: CapacitorRcCharge, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Compare the worst reverse current for a reviewed precharge bound."""
    if charge.allowable_reverse_current_a is None or charge.maximum_initial_voltage_v is None:
        return None
    check_id = f"{base}/rc-charge-reverse-current"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Reverse charge current was not compared because native evidence differs.",
        )
    delta = max(
        0,
        exact_measure(charge.maximum_initial_voltage_v)
        - exact_measure(charge.minimum_source_voltage_v),
    )
    current = delta / exact_measure(charge.minimum_series_resistance_ohm)
    try:
        display = float(current)
    except OverflowError:
        display = float("inf")
    return ElectricalCheck(
        id=check_id,
        status="PASS" if current <= exact_measure(charge.allowable_reverse_current_a) else "FAIL",
        detail=(
            f"Conservative reverse current into the source through the charge resistor. "
            f"Initial voltage: {charge.initial_voltage_basis}. Source: {charge.source_basis}. "
            f"Resistance: {charge.resistance_basis}. Limit: {charge.reverse_current_basis}."
        ),
        observed=display if isfinite(display) else None,
        unit="A",
    )
