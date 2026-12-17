"""Compare maximum capacitor stored energy with an authored allowance."""

from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def stored_energy_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    limit = requirement.stored_energy_limit
    if limit is None:
        return None
    check_id = f"{base}/stored-energy"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Stored energy was not compared because native identity or pins differ.",
        )
    energy = (
        exact_measure(limit.maximum_effective_capacitance_f)
        * exact_measure(limit.maximum_internal_voltage_v) ** 2
        / 2
    )
    try:
        display = float(energy)
    except OverflowError:
        display = float("inf")
    return ElectricalCheck(
        id=check_id,
        status="PASS" if energy <= exact_measure(limit.allowable_stored_energy_j) else "FAIL",
        detail=(
            f"Maximum stored energy at {limit.maximum_internal_voltage_v:g} V and "
            f"{limit.maximum_effective_capacitance_f:g} F must not exceed "
            f"{limit.allowable_stored_energy_j:g} J. Capacitance: {limit.capacitance_basis}. "
            f"Voltage: {limit.voltage_basis}. Limit: {limit.energy_limit_basis}."
        ),
        observed=display if isfinite(display) else None,
        unit="J",
    )
