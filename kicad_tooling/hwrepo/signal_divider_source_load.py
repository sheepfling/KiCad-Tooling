"""Bound the signed DC current drawn from a mapped divider source."""

from __future__ import annotations

from fractions import Fraction
from itertools import product
from typing import TYPE_CHECKING

from pydantic import model_validator

from .model_primitives import FiniteMeasure, NonEmptyText, StrictModel
from .voltage_divider_math import loaded_divider_exact_range

if TYPE_CHECKING:
    from collections.abc import Mapping
    from decimal import Decimal

    from .signal_divider_models import SignalDividerRequirement


class SignalDividerSourceLoadLimits(StrictModel):
    """Reviewed signed current window at the source terminal."""

    minimum_a: FiniteMeasure
    maximum_a: FiniteMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_window(self) -> SignalDividerSourceLoadLimits:
        if self.minimum_a > self.maximum_a:
            raise ValueError("Divider source load window is reversed")
        return self


def divider_source_current_bounds(
    voltage: tuple[float, float],
    top: float | Decimal,
    bottom: float | Decimal,
    tolerances: tuple[float, float],
    source: tuple[float, float],
    current: tuple[float, float],
) -> tuple[Fraction, Fraction]:
    """Bound source current, positive when delivered into the divider."""
    # Validate the shared loaded-divider domain before evaluating current.
    loaded_divider_exact_range(*voltage, top, bottom, *tolerances, *current, *source)
    lo, hi, rt, rb, tt, bt, rslo, rshi, ilo, ihi = (
        Fraction(str(value)) for value in (*voltage, top, bottom, *tolerances, *source, *current)
    )
    currents = [
        (v + load * lower) / (rs + upper + lower)
        for v, upper, lower, rs, load in product(
            (lo, hi),
            (rt * (1 - tt / 100), rt * (1 + tt / 100)),
            (rb * (1 - bt / 100), rb * (1 + bt / 100)),
            (rslo, rshi),
            (ilo, ihi),
        )
    ]
    return min(currents), max(currents)


def evaluate_divider_source_load(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
) -> tuple[tuple[float, float], str | None]:
    """Compare the source current range with the reviewed window."""
    limits, source, current = (
        requirement.source_load_limits,
        requirement.source_resistance,
        requirement.input_current,
    )
    if limits is None or source is None:
        raise ValueError("Incomplete divider source load requirements")
    top, bottom = requirement.upper_resistor.reference, requirement.lower_resistor.reference
    low, high = divider_source_current_bounds(
        (requirement.minimum_source_voltage_v, requirement.maximum_source_voltage_v),
        nominal[top],
        nominal[bottom],
        (tolerances[top], tolerances[bottom]),
        (source.minimum_ohms, source.maximum_ohms),
        (0, 0) if current is None else (current.minimum_a, current.maximum_a),
    )
    issue = None
    if low < Fraction(str(limits.minimum_a)) or high > Fraction(str(limits.maximum_a)):
        issue = "Calculated divider source current is outside authored target load window"
    return (float(low), float(high)), issue


def bounded_divider_source_load(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
) -> tuple[tuple[float, float] | None, str | None, bool]:
    """Return optional finite source-load evidence and its finding."""
    if requirement.source_load_limits is None:
        return None, None, True
    try:
        bounds, issue = evaluate_divider_source_load(requirement, nominal, tolerances)
        return bounds, issue, True
    except (KeyError, OverflowError, ValueError):
        return None, None, False
