"""Compare periodic time above continuous power with a reviewed duty limit."""

from fractions import Fraction

from .electrical_report_models import ElectricalCheck
from .electrical_simulation_models import PowerRail
from .power_rail_watt_limits import power_overload_duration
from .power_startup_envelope import finite_power_measure, power_current_totals


def rail_overload_duty_check(rail: PowerRail) -> ElectricalCheck | None:
    if (
        rail.repeated_start_period_s is None
        or rail.repeated_start_overload_duty_limit is None
        or rail.continuous_limit_w is None
        or rail.maximum_power_voltage_v is None
    ):
        return None
    period = Fraction(str(rail.repeated_start_period_s))
    steady, _ = power_current_totals(rail)
    steady_overload = steady * Fraction(str(rail.maximum_power_voltage_v)) > Fraction(
        str(rail.continuous_limit_w)
    )
    duration = period if steady_overload else power_overload_duration(rail)
    duty = duration / period
    limit = Fraction(str(rail.repeated_start_overload_duty_limit))
    return ElectricalCheck(
        id=f"power/{rail.id}/repeated-start-overload-duty",
        status="PASS" if duty <= limit else "FAIL",
        detail=f"Above-continuous duty is {duty} against {limit}. "
        f"Basis: {rail.repeated_start_overload_duty_basis}.",
        observed=finite_power_measure(duty),
        unit="ratio",
    )
