"""Reviewed resistor stress during single ideal RC component faults."""

from fractions import Fraction
from typing import TYPE_CHECKING, Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from .rc_filter_faults import RcFaultLimits
    from .rc_filter_models import RcFilterTerminations


class RcFaultResistorLimits(StrictModel):
    """Reviewed DC resistor allowances during a single fault."""

    maximum_voltage_v: ElectricalPositive
    maximum_power_w: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def rc_fault_resistor_stress(
    resistance: Fraction,
    tolerance_percent: float,
    term: "RcFilterTerminations",
    limits: "RcFaultLimits",
) -> tuple[Fraction, Fraction]:
    """Bound resistor voltage and power across all four ideal DC faults.

    With a shorted capacitor the resistor sees the source through its
    resistance. With an open capacitor the load remains in series. The
    shorted resistor and open resistor dissipate zero power.
    """
    tol = Fraction(str(tolerance_percent)) / 100
    source = Fraction(str(term.source_minimum_ohms))
    load = Fraction(str(term.load_minimum_ohms))
    voltage = max(
        abs(Fraction(str(limits.input_minimum_v))), abs(Fraction(str(limits.input_maximum_v)))
    )
    if resistance <= 0 or not 0 <= tol < 1 or source < 0 or load <= 0:
        raise ValueError("Invalid RC fault resistor stress bounds")
    low, high = resistance * (1 - tol), resistance * (1 + tol)
    maximum_voltage = voltage * high / (source + high)
    powers: list[Fraction] = []
    for other in (source, source + load):
        peak = min(max(other, low), high)
        powers.append(voltage**2 * peak / (other + peak) ** 2)
    return maximum_voltage, max(powers)


def rc_fault_resistor_issues(
    voltage: Fraction, power: Fraction, limits: RcFaultResistorLimits
) -> tuple[str, ...]:
    utilization = Fraction(str(limits.maximum_utilization_fraction))
    return tuple(
        message
        for actual, allowance, message in (
            (
                voltage,
                limits.maximum_voltage_v,
                "RC fault resistor voltage exceeds authored target",
            ),
            (power, limits.maximum_power_w, "RC fault resistor power exceeds authored target"),
        )
        if actual > Fraction(str(allowance)) * utilization
    )
