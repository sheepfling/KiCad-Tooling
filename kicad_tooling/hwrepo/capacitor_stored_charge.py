"""Compare reviewed capacitor charge with an authored allowance."""

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def stored_charge_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    limit = requirement.stored_charge_limit
    if limit is None:
        return None
    check_id = f"{base}/stored-charge"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Stored charge was not compared because native identity or pins differ.",
        )
    charge = exact_measure(limit.maximum_effective_capacitance_f) * exact_measure(
        limit.maximum_internal_voltage_v
    )
    return ElectricalCheck(
        id=check_id,
        status="PASS" if charge <= exact_measure(limit.allowable_stored_charge_c) else "FAIL",
        detail=(
            f"Maximum stored charge at {limit.maximum_internal_voltage_v:g} V and "
            f"{limit.maximum_effective_capacitance_f:g} F must not exceed "
            f"{limit.allowable_stored_charge_c:g} C. Capacitance: {limit.capacitance_basis}. "
            f"Voltage: {limit.voltage_basis}. Limit: {limit.charge_limit_basis}."
        ),
        observed=finite_fraction_display(charge),
        unit="C",
    )
