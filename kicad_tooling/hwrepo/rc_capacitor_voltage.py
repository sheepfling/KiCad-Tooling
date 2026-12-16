"""Reviewed steady-state voltage bounds for a terminated RC shunt capacitor."""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from .rc_filter_models import RcFilterRequirement, RcFilterTerminations


class RcCapacitorVoltageLimit(StrictModel):
    """Reviewed absolute input and derated capacitor voltage allowance."""

    maximum_input_voltage_v: ElectricalPositive
    allowable_v: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def rc_capacitor_dc_voltage_maximum(
    input_voltage: float,
    resistance: Decimal,
    tolerance_percent: float,
    term: RcFilterTerminations,
) -> Fraction:
    """Maximize absolute DC voltage across the shunt capacitor."""
    r = Fraction(resistance) * (1 - Fraction(str(tolerance_percent)) / 100)
    source = Fraction(str(term.source_minimum_ohms))
    load = Fraction(str(term.load_maximum_ohms))
    if r <= 0 or source < 0 or load <= 0 or input_voltage <= 0:
        raise ValueError("Invalid RC capacitor voltage bounds")
    return Fraction(str(input_voltage)) * load / (r + source + load)


def evaluate_rc_capacitor_voltage(
    requirement: RcFilterRequirement, resistance: Decimal | None, incomplete: bool
) -> tuple[float | None, str | None, bool]:
    """Evaluate an authored DC limit, keeping incomplete evidence distinct."""
    limit = requirement.capacitor_voltage_limit
    if limit is None or incomplete or resistance is None:
        return None, None, True
    if requirement.terminations is None or requirement.resistor_tolerance_percent is None:
        return (
            None,
            "RC capacitor voltage requires reviewed terminations and resistor tolerance",
            False,
        )
    try:
        exact = rc_capacitor_dc_voltage_maximum(
            limit.maximum_input_voltage_v,
            resistance,
            requirement.resistor_tolerance_percent,
            requirement.terminations,
        )
        voltage = float(exact)
        if not math.isfinite(voltage) or voltage <= 0:
            raise ValueError("Unsupported RC capacitor voltage")
    except (ValueError, OverflowError):
        return None, "RC capacitor voltage exceeds supported numeric range", False
    if exact > Fraction(str(limit.allowable_v)) * Fraction(str(limit.maximum_utilization_fraction)):
        return (
            voltage,
            f"{requirement.capacitor_reference} DC voltage exceeds authored target",
            True,
        )
    return voltage, None, True
