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
            checks.append(
                ElectricalCheck(
                    id=f"capacitor-series/{group.id}/{member.requirement_id}/single-short-declared-stress",
                    status="NOT_APPLICABLE",
                    detail="Native stack topology differs.",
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
        checks.append(
            ElectricalCheck(
                id=f"capacitor-series/{group.id}/{member.requirement_id}/single-short-declared-stress",
                status="PASS"
                if stress <= exact_measure(rating.maximum_expected_voltage_v)
                else "FAIL",
                detail=(
                    f"Full stack fault voltage {display:.6g} V must fit {rating.reference}'s declared "
                    f"forward stress {rating.maximum_expected_voltage_v:g} V."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
    return tuple(checks)


def single_short_resistor_checks(
    group: SeriesCapacitorSharing, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    """Bound stress on the resistor across the surviving capacitor."""
    if group.single_short_fault_basis is None:
        return ()
    checks: list[ElectricalCheck] = []
    voltage = exact_measure(group.maximum_stack_voltage_v)
    for resistor in group.dc_balancing:
        limits = (
            (
                "voltage",
                voltage,
                resistor.allowable_voltage_v,
                resistor.maximum_voltage_utilization,
                resistor.voltage_rating_basis,
                "V",
            ),
            (
                "power",
                voltage**2 / exact_measure(resistor.minimum_ohms),
                resistor.allowable_power_w,
                resistor.maximum_power_utilization,
                resistor.power_rating_basis,
                "W",
            ),
        )
        for kind, stress, allowance, utilization, basis, unit in limits:
            if allowance is None or utilization is None:
                continue
            check_id = f"capacitor-series/{group.id}/{resistor.requirement_id}/single-short-resistor-{kind}"
            if not applicable:
                checks.append(
                    ElectricalCheck(
                        id=check_id,
                        status="NOT_APPLICABLE",
                        detail="Native stack topology differs.",
                    )
                )
                continue
            limit = exact_measure(allowance) * exact_measure(utilization)
            try:
                display = float(stress)
            except OverflowError:
                display = float("inf")
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="PASS" if stress <= limit else "FAIL",
                    detail=(
                        f"Single-short steady {kind} for {resistor.reference} is {display:.6g} {unit}. "
                        f"Rating basis: {basis}. Fault basis: {group.single_short_fault_basis}."
                    ),
                    observed=display if isfinite(display) else None,
                    unit=unit,
                )
            )
    return tuple(checks)
