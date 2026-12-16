"""Screen the ideal DC divider's authored negligible-leakage assumption."""

from math import isfinite

from .capacitor_series_models import SeriesCapacitorSharing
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
