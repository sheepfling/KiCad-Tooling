"""Compare reviewed periodic rectangular demand with an average watt budget."""

from fractions import Fraction

from .electrical_report_models import ElectricalCheck
from .electrical_simulation_models import PowerRail
from .power_startup_envelope import finite_power_measure, power_current_totals


def rail_repeated_start_check(rail: PowerRail) -> ElectricalCheck | None:
    if (
        rail.repeated_start_period_s is None
        or rail.repeated_start_average_limit_w is None
        or rail.maximum_power_voltage_v is None
    ):
        return None
    period = Fraction(str(rail.repeated_start_period_s))
    voltage = Fraction(str(rail.maximum_power_voltage_v))
    steady, _ = power_current_totals(rail)
    charge = steady * period
    for load in rail.loads:
        excess = max(Fraction(0), Fraction(str(load.startup_a)) - Fraction(str(load.steady_a)))
        charge += excess * Fraction(str(load.startup_s))
    average = charge * voltage / period
    limit = Fraction(str(rail.repeated_start_average_limit_w))
    return ElectricalCheck(
        id=f"power/{rail.id}/repeated-start-average-power",
        status="PASS" if average <= limit else "FAIL",
        detail=f"Periodic rectangular demand averages {average} W against {limit} W. "
        f"Basis: {rail.repeated_start_basis}.",
        observed=finite_power_measure(average),
        unit="W",
    )
