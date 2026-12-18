"""Compare reviewed periodic rectangular demand with an average watt budget."""

from fractions import Fraction

from .electrical_report_models import ElectricalCheck
from .electrical_simulation_models import PowerRail
from .power_rail_overload_energy import startup_excess_energy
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


def rail_repeated_energy_check(rail: PowerRail) -> ElectricalCheck | None:
    if (
        rail.repeated_start_period_s is None
        or rail.repeated_start_energy_window_s is None
        or rail.repeated_start_energy_limit_j is None
    ):
        return None
    period = Fraction(str(rail.repeated_start_period_s))
    window = Fraction(str(rail.repeated_start_energy_window_s))
    cycles, remainder = divmod(window, period)
    # Excess demand is nonincreasing within each cycle, so a window starting
    # at a startup edge maximizes the remaining partial cycle.
    energy = cycles * startup_excess_energy(rail, period) + startup_excess_energy(rail, remainder)
    limit = Fraction(str(rail.repeated_start_energy_limit_j))
    return ElectricalCheck(
        id=f"power/{rail.id}/repeated-start-excess-energy",
        status="PASS" if energy <= limit else "FAIL",
        detail=f"Maximum above-continuous energy in {window} s is {energy} J against {limit} J. "
        f"Basis: {rail.repeated_start_energy_basis}.",
        observed=finite_power_measure(energy),
        unit="J",
    )
