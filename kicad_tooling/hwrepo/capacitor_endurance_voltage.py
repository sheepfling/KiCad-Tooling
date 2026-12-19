"""Check the operating voltage scope of a reviewed endurance rating."""

from .capacitor_endurance_models import CapacitorEnduranceScope
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck


def endurance_voltage_check(
    requirement: ComponentVoltageRatingRequirement,
    endurance: CapacitorEnduranceScope,
    base: str,
    applicable: bool,
) -> ElectricalCheck | None:
    limit = endurance.maximum_rated_voltage_v
    if limit is None:
        return None
    check_id = f"{base}/endurance-voltage-scope"
    if not applicable:
        return ElectricalCheck(
            id=check_id, status="NOT_APPLICABLE", detail="Native evidence differs."
        )
    stress = requirement.maximum_expected_voltage_v
    return ElectricalCheck(
        id=check_id,
        status="PASS" if stress <= limit else "FAIL",
        detail=(
            f"Declared forward stress {stress:g} V must fit reviewed endurance scope "
            f"{limit:g} V. Basis: {endurance.voltage_scope_basis}."
        ),
        observed=stress,
        unit="V",
    )
