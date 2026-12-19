"""Reviewed working-voltage limits for conventional regulator feedback resistors."""

from decimal import Decimal
from fractions import Fraction
from itertools import product
from typing import Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel
from .voltage_divider_math import feedback_exact_voltage_range


class RegulatorDividerVoltageLimits(StrictModel):
    """Derated absolute working-voltage allowances for both resistors."""

    upper_allowable_v: ElectricalPositive
    lower_allowable_v: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def feedback_resistor_voltage_maxima(
    reference_minimum_v: float,
    reference_maximum_v: float,
    upper_ohms: Decimal,
    lower_ohms: Decimal,
    upper_percent: float,
    lower_percent: float,
    current_minimum_a: float,
    current_maximum_a: float,
) -> tuple[Fraction, Fraction]:
    """Bound |Vref*Rupper/Rlower + I_FB*Rupper| and |Vref|."""
    feedback_exact_voltage_range(
        reference_minimum_v,
        reference_maximum_v,
        upper_ohms,
        lower_ohms,
        upper_percent,
        lower_percent,
        current_minimum_a,
        current_maximum_a,
    )
    lo, hi, upper, lower, ut, lt, ilo, ihi = (
        Fraction(str(value))
        for value in (
            reference_minimum_v,
            reference_maximum_v,
            upper_ohms,
            lower_ohms,
            upper_percent,
            lower_percent,
            current_minimum_a,
            current_maximum_a,
        )
    )
    upper_voltage = max(
        abs(top * (ref / bottom + current))
        for ref, top, bottom, current in product(
            (lo, hi),
            (upper * (1 - ut / 100), upper * (1 + ut / 100)),
            (lower * (1 - lt / 100), lower * (1 + lt / 100)),
            (ilo, ihi),
        )
    )
    return upper_voltage, hi
