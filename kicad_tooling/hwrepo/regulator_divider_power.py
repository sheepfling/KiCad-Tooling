"""Reviewed DC dissipation limits for conventional regulator feedback dividers."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class RegulatorDividerPowerLimits(StrictModel):
    """Derated allowances for both feedback resistors."""

    upper_allowable_w: ElectricalPositive
    lower_allowable_w: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def feedback_resistor_power_maxima(
    reference_minimum_v: float,
    reference_maximum_v: float,
    upper_ohms: Fraction | Decimal,
    lower_ohms: Fraction | Decimal,
    upper_percent: float,
    lower_percent: float,
    current_minimum_a: float,
    current_maximum_a: float,
) -> tuple[Fraction, Fraction]:
    """Bound I²R for the upper resistor and Vref²/R for the lower resistor."""
    upper_ohms, lower_ohms = Fraction(upper_ohms), Fraction(lower_ohms)
    upper_scale = Fraction(str(upper_percent)) / 100
    lower_scale = Fraction(str(lower_percent)) / 100
    if not (upper_ohms > 0 and lower_ohms > 0 and 0 <= upper_scale < 1 and 0 <= lower_scale < 1):
        raise ValueError("Invalid feedback resistance bounds")
    references = (Fraction(str(reference_minimum_v)), Fraction(str(reference_maximum_v)))
    reference = references[1]
    lower_min = lower_ohms * (1 - lower_scale)
    lower_max = lower_ohms * (1 + lower_scale)
    upper_max = upper_ohms * (1 + upper_scale)
    currents = (Fraction(str(current_minimum_a)), Fraction(str(current_maximum_a)))
    # For a signed pin current, either endpoint can maximize the squared current.
    upper_current = max(
        abs(ref / lower + current)
        for ref in references
        for lower in (lower_min, lower_max)
        for current in currents
    )
    return upper_current**2 * upper_max, reference**2 / lower_min
