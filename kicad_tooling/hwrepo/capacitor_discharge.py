"""Bound reverse voltage during an authored monotonic capacitive discharge."""

from math import isfinite

from .capacitor_series_models import SeriesCapacitorSharing
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def discharge_reverse_checks(
    group: SeriesCapacitorSharing,
    requirements: dict[str, ComponentVoltageRatingRequirement],
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    if group.minimum_discharge_stack_voltage_v is None:
        return ()
    checks: list[ElectricalCheck] = []
    for member in group.members:
        check_id = f"capacitor-series/{group.id}/{member.requirement_id}/discharge-reverse-voltage"
        rating = requirements[member.requirement_id.casefold()]
        if not applicable or rating.allowable_reverse_voltage_v is None:
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail="Stack or reverse rating evidence differs.",
                )
            )
            checks.append(
                ElectricalCheck(
                    id=f"capacitor-series/{group.id}/{member.requirement_id}/discharge-declared-reverse",
                    status="NOT_APPLICABLE",
                    detail="Stack or reverse rating evidence differs.",
                )
            )
            continue
        inverse = 1 / exact_measure(member.minimum_capacitance_f)
        others = sum(
            1 / exact_measure(other.maximum_capacitance_f)
            for other in group.members
            if other.requirement_id != member.requirement_id
        )
        initial_min = exact_measure(member.initial_voltage_min_v or 0)
        other_maximum = sum(
            exact_measure(other.initial_voltage_max_v or 0)
            for other in group.members
            if other.requirement_id != member.requirement_id
        )
        drop = max(
            0, initial_min + other_maximum - exact_measure(group.minimum_discharge_stack_voltage_v)
        )
        reverse = max(0, drop * inverse / (inverse + others) - initial_min)
        try:
            display = float(reverse)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS"
                if reverse <= exact_measure(rating.allowable_reverse_voltage_v)
                else "FAIL",
                detail=(
                    f"Conservative discharge reverse voltage for {rating.reference} is {display:.6g} V. "
                    f"Discharge basis: {group.discharge_basis}. Rating basis: {rating.reverse_voltage_basis}."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
        declared = rating.maximum_expected_reverse_voltage_v
        checks.append(
            ElectricalCheck(
                id=f"capacitor-series/{group.id}/{member.requirement_id}/discharge-declared-reverse",
                status="PASS"
                if declared is not None and reverse <= exact_measure(declared)
                else "FAIL",
                detail=(
                    f"Discharge reverse bound {display:.6g} V must fit the declared reverse stress "
                    f"for {rating.reference}."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
    return tuple(checks)
