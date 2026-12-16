"""Reviewed ideal DC dissipation limits for a mapped LED series resistor."""

from __future__ import annotations

from fractions import Fraction
from typing import Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class LedResistorPowerLimit(StrictModel):
    """Project-reviewed derated allowance and maximum utilization."""

    allowable_w: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def led_resistor_power_maximum(
    source_maximum_v: float,
    forward_minimum_v: float,
    resistance_ohms: Fraction,
    tolerance_percent: float,
) -> Fraction:
    """Bound ideal DC series dissipation at maximum drop and minimum resistance."""
    minimum_resistance = resistance_ohms * (1 - Fraction(str(tolerance_percent)) / 100)
    if minimum_resistance <= 0:
        raise ValueError("LED series resistance must remain positive")
    drop = max(Fraction(0), Fraction(str(source_maximum_v)) - Fraction(str(forward_minimum_v)))
    return drop**2 / minimum_resistance
