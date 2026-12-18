"""Compare simultaneous rail envelopes with reviewed watt limits."""

from fractions import Fraction

from .electrical_report_models import ElectricalCheck
from .electrical_simulation_models import PowerRail
from .power_startup_envelope import finite_power_measure, power_current_totals


def power_overload_duration(rail: PowerRail) -> Fraction:
    """Find the last simultaneous startup interval above the continuous watt limit."""
    if rail.maximum_power_voltage_v is None or rail.continuous_limit_w is None:
        return Fraction(0)
    voltage = Fraction(str(rail.maximum_power_voltage_v))
    limit = Fraction(str(rail.continuous_limit_w))
    steady, _ = power_current_totals(rail)
    excess: dict[Fraction, Fraction] = {}
    for load in rail.loads:
        delta = Fraction(str(load.startup_a)) - Fraction(str(load.steady_a))
        if delta > 0 and load.startup_s > 0:
            duration = Fraction(str(load.startup_s))
            excess[duration] = excess.get(duration, Fraction(0)) + delta
    active = steady
    for duration in sorted(excess, reverse=True):
        active += excess[duration]
        if active * voltage > limit:
            return duration
    return Fraction(0)


def rail_watt_checks(rail: PowerRail) -> tuple[ElectricalCheck, ...]:
    """Use the maximum reviewed voltage for continuous and startup demand."""
    if rail.maximum_power_voltage_v is None:
        return ()
    steady, peak = power_current_totals(rail)
    voltage = Fraction(str(rail.maximum_power_voltage_v))
    checks: list[ElectricalCheck] = []
    for name, current, limit in (
        ("continuous", steady, rail.continuous_limit_w),
        ("peak", peak, rail.peak_limit_w),
    ):
        if limit is None:
            continue
        power = current * voltage
        checks.append(
            ElectricalCheck(
                id=f"power/{rail.id}/{name}-watt-limit",
                status="PASS" if power <= Fraction(str(limit)) else "FAIL",
                detail=(
                    f"Reviewed {name} demand at {rail.maximum_power_voltage_v:g} V is {power} W "
                    f"against {limit:g} W. Basis: {rail.power_limit_basis}."
                ),
                observed=finite_power_measure(power),
                unit="W",
            )
        )
    if rail.peak_power_duration_limit_s is not None and rail.continuous_limit_w is not None:
        duration = power_overload_duration(rail)
        steady_overload = steady * voltage > Fraction(str(rail.continuous_limit_w))
        checks.append(
            ElectricalCheck(
                id=f"power/{rail.id}/watt-overload-duration",
                status="PASS"
                if not steady_overload
                and duration <= Fraction(str(rail.peak_power_duration_limit_s))
                else "FAIL",
                detail=(
                    "Steady demand exceeds the continuous watt limit."
                    if steady_overload
                    else f"Demand exceeds the continuous watt limit for {duration} s versus "
                    f"{rail.peak_power_duration_limit_s:g} s. Basis: {rail.power_limit_basis}."
                ),
                observed=None if steady_overload else finite_power_measure(duration),
                unit="s",
            )
        )
    return tuple(checks)
