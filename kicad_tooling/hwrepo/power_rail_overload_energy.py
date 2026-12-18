"""Integrate reviewed rectangular rail demand above the continuous watt limit."""

from fractions import Fraction

from .electrical_report_models import ElectricalCheck
from .electrical_simulation_models import PowerRail
from .power_startup_envelope import finite_power_measure, power_current_totals


def startup_excess_energy(rail: PowerRail, window: Fraction) -> Fraction:
    """Integrate above-limit demand from startup through a bounded window."""
    assert rail.maximum_power_voltage_v is not None and rail.continuous_limit_w is not None
    voltage = Fraction(str(rail.maximum_power_voltage_v))
    limit = Fraction(str(rail.continuous_limit_w))
    steady, _ = power_current_totals(rail)
    ending: dict[Fraction, Fraction] = {}
    for load in rail.loads:
        excess = Fraction(str(load.startup_a)) - Fraction(str(load.steady_a))
        if excess > 0 and load.startup_s > 0:
            duration = min(Fraction(str(load.startup_s)), window)
            ending[duration] = ending.get(duration, Fraction(0)) + excess
    active = steady + sum(ending.values(), Fraction(0))
    previous = Fraction(0)
    energy = Fraction(0)
    for end, excess in sorted(ending.items()):
        energy += max(Fraction(0), active * voltage - limit) * (end - previous)
        active -= excess
        previous = end
    return energy + max(Fraction(0), active * voltage - limit) * (window - previous)


def rail_overload_energy_check(rail: PowerRail) -> ElectricalCheck | None:
    """Bound excess energy over the full startup interval at maximum voltage."""
    if (
        rail.startup_excess_energy_limit_j is None
        or rail.continuous_limit_w is None
        or rail.maximum_power_voltage_v is None
    ):
        return None
    voltage = Fraction(str(rail.maximum_power_voltage_v))
    limit = Fraction(str(rail.continuous_limit_w))
    steady, _ = power_current_totals(rail)
    if steady * voltage > limit:
        return ElectricalCheck(
            id=f"power/{rail.id}/startup-excess-energy",
            status="FAIL",
            detail="Steady demand exceeds the continuous watt limit; excess energy is unbounded.",
            unit="J",
        )
    end = max((Fraction(str(load.startup_s)) for load in rail.loads), default=Fraction(0))
    energy = startup_excess_energy(rail, end)
    allowance = Fraction(str(rail.startup_excess_energy_limit_j))
    return ElectricalCheck(
        id=f"power/{rail.id}/startup-excess-energy",
        status="PASS" if energy <= allowance else "FAIL",
        detail=f"Rectangular startup demand above {limit} W integrates to {energy} J; "
        f"allowance {allowance} J. Basis: {rail.startup_excess_energy_basis}.",
        observed=finite_power_measure(energy),
        unit="J",
    )
