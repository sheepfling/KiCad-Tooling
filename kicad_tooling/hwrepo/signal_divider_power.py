"""Exact unloaded DC dissipation bounds for a resistive signal divider."""

from __future__ import annotations

import math
from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction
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
    """Maximize each resistor's I²R over independent resistance intervals."""
    values = (
        source_maximum_v,
        top_ohms,
        bottom_ohms,
        top_percent,
        bottom_percent,
        source_minimum_ohms,
    )
    if not all(math.isfinite(value) for value in values) or not (
        source_maximum_v >= 0
        and top_ohms > 0
        and bottom_ohms > 0
        and 0 <= top_percent < 100
        and 0 <= bottom_percent < 100
        and source_minimum_ohms >= 0
    ):
        raise ValueError("Invalid unloaded divider power bounds")
    voltage, top, bottom, tt, bt, source = (Fraction(str(value)) for value in values)
    tops = (top * (1 - tt / 100), top * (1 + tt / 100))
    bottoms = (bottom * (1 - bt / 100), bottom * (1 + bt / 100))
    # For each fixed opposite resistor, P=V²R/(R+Rother+Rs)² peaks at R=Rother+Rs.
    upper = [
        voltage**2 * rt / (source + rt + rb) ** 2
        for rb in bottoms
        for rt in (*tops, min(max(source + rb, tops[0]), tops[1]))
    ]
    lower = [
        voltage**2 * rb / (source + rt + rb) ** 2
        for rt in tops
        for rb in (*bottoms, min(max(source + rt, bottoms[0]), bottoms[1]))
    ]
    return max(upper), max(lower)


def evaluate_divider_power(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
) -> tuple[float, float, tuple[str, ...]]:
    """Compare unloaded dissipation with the reviewed derated allowances."""
    limits, source = requirement.power_limits, requirement.source_resistance
    if limits is None or source is None or requirement.input_current is not None:
        raise ValueError("Incomplete unloaded power requirements")
    top, bottom = requirement.upper_resistor.reference, requirement.lower_resistor.reference
    upper, lower = divider_unloaded_power_maxima(
        requirement.maximum_source_voltage_v,
        nominal[top],
        nominal[bottom],
        tolerances[top],
        tolerances[bottom],
        source.minimum_ohms,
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
