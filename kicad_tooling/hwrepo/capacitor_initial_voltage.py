"""Bound positive capacitive voltage after an applied stack voltage increase."""

from math import isfinite

from .capacitor_series_models import SeriesCapacitorSharing
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def initial_voltage_checks(
    group: SeriesCapacitorSharing,
    requirements: dict[str, ComponentVoltageRatingRequirement],
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    if group.members[0].initial_voltage_min_v is None:
        return ()
    checks: list[ElectricalCheck] = []
    for member in group.members:
        check_id = f"capacitor-series/{group.id}/{member.requirement_id}/initial-voltage-bound"
        if not applicable:
            checks.append(
                ElectricalCheck(
                    id=check_id, status="NOT_APPLICABLE", detail="Native stack topology differs."
                )
            )
            checks.append(
                ElectricalCheck(
                    id=f"capacitor-series/{group.id}/{member.requirement_id}/initial-declared-stress",
                    status="NOT_APPLICABLE",
                    detail="Native stack topology differs.",
                )
            )
            continue
        inverse = 1 / exact_measure(member.minimum_capacitance_f)
        others = sum(
            1 / exact_measure(other.maximum_capacitance_f)
            for other in group.members
            if other.requirement_id != member.requirement_id
        )
        initial_max = exact_measure(member.initial_voltage_max_v or 0)
        other_minimum = sum(
            exact_measure(other.initial_voltage_min_v or 0)
            for other in group.members
            if other.requirement_id != member.requirement_id
        )
        # The member's initial voltage also contributes to the initial stack
        # voltage. Its coefficient after charge redistribution is 1 - share.
        delta = max(0, exact_measure(group.maximum_stack_voltage_v) - initial_max - other_minimum)
        stress = initial_max + delta * inverse / (inverse + others)
        rating = requirements[member.requirement_id.casefold()]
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
                    f"Conservative positive voltage after a stack increase is {display:.6g} V for {rating.reference}. "
                    f"Initial basis: {member.initial_voltage_basis}. Other member minima and "
                    "worst-case capacitance ratios are applied."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
        checks.append(
            ElectricalCheck(
                id=f"capacitor-series/{group.id}/{member.requirement_id}/initial-declared-stress",
                status="PASS"
                if stress <= exact_measure(rating.maximum_expected_voltage_v)
                else "FAIL",
                detail=(
                    f"Precharged stack bound {display:.6g} V must fit {rating.reference}'s declared "
                    f"forward stress {rating.maximum_expected_voltage_v:g} V."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
    return tuple(checks)
