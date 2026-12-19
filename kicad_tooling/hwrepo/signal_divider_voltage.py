"""Working-voltage limits for mapped signal-divider resistors."""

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


class SignalDividerVoltageLimits(StrictModel):
    """Reviewed maximum absolute working voltages and utilization."""

    upper_allowable_v: ElectricalPositive
    lower_allowable_v: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def divider_resistor_voltage_maxima(
    voltage_bounds: tuple[float, float],
    top_ohms: float | Decimal,
    bottom_ohms: float | Decimal,
    top_percent: float,
    bottom_percent: float,
    source_bounds: tuple[float, float],
    current_bounds: tuple[float, float],
) -> tuple[Fraction, Fraction]:
    """Return maximum absolute resistor voltages over independent DC bounds.

    Each signed voltage is linear-fractional in each independent variable
    with a positive denominator, so its extrema occur at interval corners.
    """
    values = (
        *voltage_bounds,
        top_ohms,
        bottom_ohms,
        top_percent,
        bottom_percent,
        *source_bounds,
        *current_bounds,
    )
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Divider voltage inputs must be finite")
    lo, hi, top, bottom, tt, bt, rs_lo, rs_hi, i_lo, i_hi = (
        Fraction(str(value)) for value in values
    )
    if not (
        0 <= lo <= hi
        and top > 0
        and bottom > 0
        and 0 <= tt < 100
        and 0 <= bt < 100
        and 0 <= rs_lo <= rs_hi
        and i_lo <= i_hi
    ):
        raise ValueError("Invalid divider voltage bounds")
    upper: list[Fraction] = []
    lower: list[Fraction] = []
    for v, rt, rb, rs, current in product(
        (lo, hi),
        (top * (1 - tt / 100), top * (1 + tt / 100)),
        (bottom * (1 - bt / 100), bottom * (1 + bt / 100)),
        (rs_lo, rs_hi),
        (i_lo, i_hi),
    ):
        total = rs + rt + rb
        upper.append(abs(rt * (v + current * rb) / total))
        lower.append(abs(rb * (v - current * (rs + rt)) / total))
    return max(upper), max(lower)


def evaluate_divider_voltage(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
) -> tuple[float, float, tuple[str, ...]]:
    """Compare bounded absolute voltages with reviewed working limits."""
    limits, source, current = (
        requirement.voltage_limits,
        requirement.source_resistance,
        requirement.input_current,
    )
    if limits is None or source is None:
        raise ValueError("Incomplete divider voltage requirements")
    top, bottom = requirement.upper_resistor.reference, requirement.lower_resistor.reference
    upper, lower = divider_resistor_voltage_maxima(
        (requirement.minimum_source_voltage_v, requirement.maximum_source_voltage_v),
        nominal[top],
        nominal[bottom],
        tolerances[top],
        tolerances[bottom],
        (source.minimum_ohms, source.maximum_ohms),
        (0, 0) if current is None else (current.minimum_a, current.maximum_a),
    )
    bounds = float(upper), float(lower)
    if not all(math.isfinite(value) for value in bounds):
        raise ValueError("Unsupported divider voltage")
    issues = tuple(
        f"{reference} working voltage exceeds authored target "
        f"{allowance:g} V × {limits.maximum_utilization_fraction:g}"
        for reference, voltage, allowance in (
            (top, upper, limits.upper_allowable_v),
            (bottom, lower, limits.lower_allowable_v),
        )
        if voltage > Fraction(str(allowance)) * Fraction(str(limits.maximum_utilization_fraction))
    )
    return *bounds, issues
