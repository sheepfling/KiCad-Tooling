"""Exact unloaded DC dissipation bounds for a resistive signal divider."""

from __future__ import annotations

import math
from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction
from itertools import product
from typing import TYPE_CHECKING, Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerRequirement


class SignalDividerPowerLimits(StrictModel):
    """Reviewed derated allowances for the two mapped resistors."""

    upper_allowable_w: ElectricalPositive
    lower_allowable_w: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def divider_unloaded_power_maxima(
    source_maximum_v: float,
    top_ohms: float | Decimal,
    bottom_ohms: float | Decimal,
    top_percent: float,
    bottom_percent: float,
    source_minimum_ohms: float,
) -> tuple[Fraction, Fraction]:
    """Maximize each resistor's unloaded I²R over independent bounds."""
    return divider_loaded_power_maxima(
        source_maximum_v,
        top_ohms,
        bottom_ohms,
        top_percent,
        bottom_percent,
        source_minimum_ohms,
        source_minimum_ohms,
        0,
        0,
    )


def divider_loaded_power_maxima(
    source_maximum_v: float,
    top_ohms: float | Decimal,
    bottom_ohms: float | Decimal,
    top_percent: float,
    bottom_percent: float,
    source_minimum_ohms: float,
    source_maximum_ohms: float,
    current_minimum_a: float,
    current_maximum_a: float,
    *,
    source_minimum_v: float = 0,
) -> tuple[Fraction, Fraction]:
    """Bound resistor dissipation with signed receiver current.

    For fixed other variables each resistor's power peaks at an interval
    endpoint or when its resistance equals the remaining series resistance.
    The other variables enter each current as a linear-fractional function,
    so their absolute-current maxima occur at interval endpoints.
    """
    values = (
        source_maximum_v,
        top_ohms,
        bottom_ohms,
        top_percent,
        bottom_percent,
        source_minimum_ohms,
        source_maximum_ohms,
        current_minimum_a,
        current_maximum_a,
        source_minimum_v,
    )
    if not all(math.isfinite(value) for value in values) or not (
        0 <= source_minimum_v <= source_maximum_v
        and top_ohms > 0
        and bottom_ohms > 0
        and 0 <= top_percent < 100
        and 0 <= bottom_percent < 100
        and 0 <= source_minimum_ohms <= source_maximum_ohms
        and current_minimum_a <= current_maximum_a
    ):
        raise ValueError("Invalid loaded divider power bounds")
    voltage, top, bottom, tt, bt, rs_lo, rs_hi, i_lo, i_hi, voltage_min = (
        Fraction(str(value)) for value in values
    )
    tops = (top * (1 - tt / 100), top * (1 + tt / 100))
    bottoms = (bottom * (1 - bt / 100), bottom * (1 + bt / 100))
    upper: list[Fraction] = []
    lower: list[Fraction] = []
    # Signed receiver current can make either voltage endpoint worst.
    for v, rs, current in product((voltage_min, voltage), (rs_lo, rs_hi), (i_lo, i_hi)):
        for rb in bottoms:
            peak = min(max(rs + rb, tops[0]), tops[1])
            for rt in (*tops, peak):
                upper.append((v + current * rb) ** 2 * rt / (rs + rt + rb) ** 2)
        for rt in tops:
            peak = min(max(rs + rt, bottoms[0]), bottoms[1])
            for rb in (*bottoms, peak):
                lower.append((v - current * (rs + rt)) ** 2 * rb / (rs + rt + rb) ** 2)
    return max(upper), max(lower)


def evaluate_divider_power(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
) -> tuple[float, float, tuple[str, ...]]:
    """Compare bounded dissipation with the reviewed derated allowances."""
    limits, source = requirement.power_limits, requirement.source_resistance
    if limits is None or source is None:
        raise ValueError("Incomplete divider power requirements")
    top, bottom = requirement.upper_resistor.reference, requirement.lower_resistor.reference
    current = requirement.input_current
    upper, lower = divider_loaded_power_maxima(
        requirement.maximum_source_voltage_v,
        nominal[top],
        nominal[bottom],
        tolerances[top],
        tolerances[bottom],
        source.minimum_ohms,
        source.maximum_ohms,
        0 if current is None else current.minimum_a,
        0 if current is None else current.maximum_a,
        source_minimum_v=requirement.minimum_source_voltage_v,
    )
    bounds = float(upper), float(lower)
    if not all(math.isfinite(value) for value in bounds):
        raise ValueError("Unsupported divider power")
    issues = tuple(
        f"{reference} dissipation exceeds authored target "
        f"{allowance:g} W × {limits.maximum_utilization_fraction:g}"
        for reference, power, allowance in (
            (top, upper, limits.upper_allowable_w),
            (bottom, lower, limits.lower_allowable_w),
        )
        if power > Fraction(str(allowance)) * Fraction(str(limits.maximum_utilization_fraction))
    )
    return *bounds, issues
