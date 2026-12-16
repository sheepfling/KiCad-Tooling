"""Screen the ideal DC divider's authored negligible-leakage assumption."""

from math import isfinite

from .capacitor_dc_balancing import balance_voltage_bound
from .capacitor_series_models import SeriesCapacitorSharing
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def leakage_screen_check(group: SeriesCapacitorSharing) -> ElectricalCheck | None:
    screen = group.leakage_screen
    if screen is None:
        return None
    resistance = sum(exact_measure(item.maximum_ohms) for item in group.dc_balancing)
    minimum_current = exact_measure(screen.minimum_stack_voltage_v) / resistance
    fraction = exact_measure(screen.maximum_total_leakage_a) / minimum_current
    try:
        display = float(fraction)
    except OverflowError:
        display = float("inf")
    return ElectricalCheck(
        id=f"capacitor-series/{group.id}/leakage-screen",
        status="PASS" if fraction <= exact_measure(screen.maximum_leakage_fraction) else "FAIL",
        detail=(
            f"Authored total leakage is {display:.6g} of minimum ideal divider current. "
            f"Limit: {screen.maximum_leakage_fraction:g}. Basis: {screen.basis}. "
            "This screens an assumption and does not calculate leakage-adjusted voltages."
        ),
        observed=display if isfinite(display) else None,
        unit="fraction",
    )


def leakage_adjusted_voltage_checks(
    group: SeriesCapacitorSharing,
    requirements: dict[str, ComponentVoltageRatingRequirement],
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    screen = group.leakage_screen
    if screen is None:
        return ()
    checks: list[ElectricalCheck] = []
    for resistor in group.dc_balancing:
        check_id = f"capacitor-series/{group.id}/{resistor.requirement_id}/leakage-adjusted-voltage"
        if not applicable:
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail="Leakage screen or native topology differs.",
                )
            )
            continue
        # Parallel leakage is nonnegative and its total is bounded. The change
        # in any stage voltage is bounded by total leakage times its resistance.
        stress = balance_voltage_bound(group, resistor) + exact_measure(
            screen.maximum_total_leakage_a
        ) * exact_measure(resistor.maximum_ohms)
        rating = requirements[resistor.requirement_id.casefold()]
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
                    f"Conservative DC voltage bound for {rating.reference} is {display:.6g} V including authored leakage. "
                    f"Leakage basis: {screen.basis}. This bound excludes transient and reverse-voltage qualification."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
    return tuple(checks)


def leakage_adjusted_power_checks(
    group: SeriesCapacitorSharing, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    screen = group.leakage_screen
    if screen is None:
        return ()
    checks: list[ElectricalCheck] = []
    for resistor in group.dc_balancing:
        if resistor.allowable_power_w is None or resistor.maximum_power_utilization is None:
            continue
        check_id = f"capacitor-series/{group.id}/{resistor.requirement_id}/leakage-adjusted-power"
        if not applicable:
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail="Leakage screen or native topology differs.",
                )
            )
            continue
        voltage = balance_voltage_bound(group, resistor) + exact_measure(
            screen.maximum_total_leakage_a
        ) * exact_measure(resistor.maximum_ohms)
        power = voltage**2 / exact_measure(resistor.minimum_ohms)
        limit = exact_measure(resistor.allowable_power_w) * exact_measure(
            resistor.maximum_power_utilization
        )
        try:
            display = float(power)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if power <= limit else "FAIL",
                detail=(
                    f"Conservative leakage-adjusted power for {resistor.reference} is {display:.6g} W. "
                    f"Rating basis: {resistor.power_rating_basis}. This bound uses minimum resistance."
                ),
                observed=display if isfinite(display) else None,
                unit="W",
            )
        )
    return tuple(checks)
