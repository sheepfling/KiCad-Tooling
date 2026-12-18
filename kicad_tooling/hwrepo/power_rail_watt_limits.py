"""Compare simultaneous rail envelopes with reviewed watt limits."""

from fractions import Fraction

from .electrical_report_models import ElectricalCheck
from .electrical_simulation_models import PowerRail
from .power_startup_envelope import finite_power_measure, power_current_totals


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
    return tuple(checks)
