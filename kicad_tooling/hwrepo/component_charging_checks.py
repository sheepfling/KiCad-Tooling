"""Compare linear-ramp capacitor current with a reviewed source budget."""

from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def charging_current_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Use I = C dV/dt only for the project-declared linear ramp."""
    envelope = requirement.charging_envelope
    if envelope is None:
        return None
    check_id = f"{base}/charging-current"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Charging current was not compared because native identity or pin evidence differs.",
        )
    demand = exact_measure(envelope.maximum_capacitance_f) * exact_measure(
        envelope.voltage_change_v
    ) / exact_measure(envelope.minimum_ramp_s) + exact_measure(envelope.concurrent_load_a)
    try:
        display = float(demand)
    except OverflowError:
        display = float("inf")
    return ElectricalCheck(
        id=check_id,
        status="PASS" if demand <= exact_measure(envelope.allowable_source_current_a) else "FAIL",
        detail=(
            f"Linear charging of {envelope.maximum_capacitance_f:g} F through "
            f"{envelope.voltage_change_v:g} V in {envelope.minimum_ramp_s:g} s plus "
            f"{envelope.concurrent_load_a:g} A concurrent load versus "
            f"{envelope.allowable_source_current_a:g} A source allowance. "
            f"Capacitance: {envelope.capacitance_basis}. Ramp: {envelope.ramp_basis}. "
            f"Source: {envelope.source_current_basis}."
        ),
        observed=display if isfinite(display) else None,
        unit="A",
    )
