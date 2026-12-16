"""Check the surviving capacitor in an authored two-capacitor short fault."""

from math import isfinite

from .capacitor_series_models import SeriesCapacitorSharing
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def single_short_voltage_checks(
    group: SeriesCapacitorSharing,
    requirements: dict[str, ComponentVoltageRatingRequirement],
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    if group.single_short_fault_basis is None:
        return ()
    checks: list[ElectricalCheck] = []
    for member in group.members:
        rating = requirements[member.requirement_id.casefold()]
        check_id = f"capacitor-series/{group.id}/{member.requirement_id}/single-short-voltage"
        if not applicable:
            checks.append(
                ElectricalCheck(
                    id=check_id, status="NOT_APPLICABLE", detail="Native stack topology differs."
                )
            )
            continue
        stress = exact_measure(group.maximum_stack_voltage_v)
        limit = exact_measure(
            rating.derated_allowable_voltage_v or rating.rated_working_voltage_v
        ) * exact_measure(rating.maximum_utilization_fraction)
        try:
            display = float(stress)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if stress <= limit else "FAIL",
                detail=(
                    f"With the other capacitor shorted, {rating.reference} sees the full stack voltage. "
                    f"Fault basis: {group.single_short_fault_basis}. This excludes fault transients."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
    return tuple(checks)
