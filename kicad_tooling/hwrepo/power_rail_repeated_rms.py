"""Compare periodic rectangular current with a reviewed RMS current limit."""

from fractions import Fraction

from .electrical_report_models import ElectricalCheck
from .electrical_simulation_models import PowerRail
from .power_startup_envelope import finite_power_measure, power_current_totals


def rail_repeated_rms_check(rail: PowerRail) -> ElectricalCheck | None:
    if rail.repeated_start_period_s is None or rail.repeated_start_rms_limit_a is None:
        return None
    period = Fraction(str(rail.repeated_start_period_s))
    limit = Fraction(str(rail.repeated_start_rms_limit_a))
    steady, _ = power_current_totals(rail)
    ending: dict[Fraction, Fraction] = {}
    for load in rail.loads:
        excess = Fraction(str(load.startup_a)) - Fraction(str(load.steady_a))
        if excess > 0 and load.startup_s > 0:
            end = Fraction(str(load.startup_s))
            ending[end] = ending.get(end, Fraction(0)) + excess
    current = steady + sum(ending.values(), Fraction(0))
    previous = Fraction(0)
    integral = Fraction(0)
    for end, excess in sorted(ending.items()):
        integral += current**2 * (end - previous)
        current -= excess
        previous = end
    mean_square = (integral + current**2 * (period - previous)) / period
    return ElectricalCheck(
        id=f"power/{rail.id}/repeated-start-rms-current",
        status="PASS" if mean_square <= limit**2 else "FAIL",
        detail=f"Periodic mean-square current is {mean_square} A² against RMS limit "
        f"{limit} A. Basis: {rail.repeated_start_rms_basis}.",
        observed=finite_power_measure(mean_square),
        unit="A^2",
    )
