"""Reviewed DC power bounds for a terminated first-order RC series resistor."""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from .rc_filter_models import RcFilterRequirement, RcFilterTerminations


class RcResistorPowerLimit(StrictModel):
    """Reviewed maximum absolute input voltage and derated resistor allowance."""

    maximum_input_voltage_v: ElectricalPositive
    allowable_w: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def rc_resistor_dc_power_maximum(
    input_voltage: float,
    resistance: Decimal,
    tolerance_percent: float,
    source_minimum_ohms: float,
    load_minimum_ohms: float,
) -> Fraction:
    """Maximize V²R/(R+Rs+RL)² over the independent series resistance interval."""
    nominal = Fraction(resistance)
    tolerance = Fraction(str(tolerance_percent)) / 100
    other = Fraction(str(source_minimum_ohms)) + Fraction(str(load_minimum_ohms))
    if not (nominal > 0 and 0 <= tolerance < 1 and other > 0 and input_voltage > 0):
        raise ValueError("Invalid RC resistor power bounds")
    low, high = nominal * (1 - tolerance), nominal * (1 + tolerance)
    peak = min(max(other, low), high)
    return Fraction(str(input_voltage)) ** 2 * peak / (peak + other) ** 2


def evaluate_rc_resistor_power(
    limit: RcResistorPowerLimit,
    resistance: Decimal,
    tolerance: float | None,
    term: RcFilterTerminations | None,
    reference: str,
) -> tuple[float | None, str | None, bool]:
    """Evaluate a configured limit, preserving incomplete versus out-of-range evidence."""
    if term is None or tolerance is None:
        return None, "RC power requires reviewed terminations and resistor tolerance", False
    try:
        exact = rc_resistor_dc_power_maximum(
            limit.maximum_input_voltage_v,
            resistance,
            tolerance,
            term.source_minimum_ohms,
            term.load_minimum_ohms,
        )
        power = float(exact)
        if not math.isfinite(power) or power <= 0:
            raise ValueError("Unsupported RC resistor power")
    except (ValueError, OverflowError):
        return None, "RC resistor power exceeds supported numeric range", False
    if exact > Fraction(str(limit.allowable_w)) * Fraction(str(limit.maximum_utilization_fraction)):
        return (
            power,
            (
                f"{reference} dissipation exceeds authored target "
                f"{limit.allowable_w:g} W × {limit.maximum_utilization_fraction:g}"
            ),
            True,
        )
    return power, None, True


def evaluate_rc_power_for_filter(
    requirement: RcFilterRequirement, resistance: Decimal | None, incomplete: bool
) -> tuple[float | None, str | None, bool]:
    """Evaluate power only for a complete mapped filter."""
    if requirement.power_limit is None or resistance is None or incomplete:
        return None, None, True
    return evaluate_rc_resistor_power(
        requirement.power_limit,
        resistance,
        requirement.resistor_tolerance_percent,
        requirement.terminations,
        requirement.resistor_reference,
    )
