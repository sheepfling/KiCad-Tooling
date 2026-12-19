"""Reviewed positive-clamp DC injection screening for a mapped divider."""

from __future__ import annotations

import math
from fractions import Fraction
from itertools import product
from typing import TYPE_CHECKING

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from collections.abc import Mapping
    from decimal import Decimal

    from .signal_divider_models import SignalDividerRequirement


def bounded_divider_clamp(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
) -> tuple[float | None, str | None, bool]:
    """Return a finite result or mark the calculation unsupported."""
    try:
        current, issue = evaluate_divider_upper_clamp(requirement, nominal, tolerances)
        if not math.isfinite(current):
            raise ValueError("Unsupported clamp current")
        return current, issue, True
    except (KeyError, ValueError, OverflowError):
        return None, None, False


def append_divider_clamp_result(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
    issues: list[str],
    eligible: bool,
) -> tuple[float | None, bool]:
    """Append a clamp violation only for a supported mapped topology."""
    if requirement.upper_clamp is None or not eligible:
        return None, True
    current, issue, valid = bounded_divider_clamp(requirement, nominal, tolerances)
    if issue is not None:
        issues.append(issue)
    return current, valid


class SignalDividerUpperClamp(StrictModel):
    """Reviewed positive clamp voltage and allowable DC injection current."""

    minimum_clamp_v: ElectricalPositive
    maximum_injection_a: ElectricalPositive
    basis: NonEmptyText


def divider_upper_clamp_current(
    source_maximum_v: float,
    top_ohms: float | Decimal,
    bottom_ohms: float | Decimal,
    top_tolerance: float,
    bottom_tolerance: float,
    source_minimum_ohms: float,
    source_maximum_ohms: float,
    receiver_minimum_a: float,
    clamp_minimum_v: float,
) -> Fraction:
    """Bound current into an ideal positive clamp using independent DC bounds.

    Receiver current is positive into the receiver. The clamp voltage is a
    reviewed minimum, and the source and resistor bounds are independent.
    """
    values = (
        source_maximum_v,
        top_ohms,
        bottom_ohms,
        top_tolerance,
        bottom_tolerance,
        source_minimum_ohms,
        source_maximum_ohms,
        receiver_minimum_a,
        clamp_minimum_v,
    )
    v, top, bottom, tt, bt, rs_min, rs_max, current, clamp = (
        Fraction(str(value)) for value in values
    )
    if not (
        v >= 0
        and top > 0
        and bottom > 0
        and 0 <= tt < 100
        and 0 <= bt < 100
        and 0 <= rs_min <= rs_max
        and clamp > 0
    ):
        raise ValueError("Invalid divider clamp bounds")
    return max(
        Fraction(0),
        *(
            (v - clamp) / (rs + rt) - clamp / rb - current
            for rs, rt, rb in product(
                (rs_min, rs_max),
                (top * (1 - tt / 100), top * (1 + tt / 100)),
                (bottom * (1 - bt / 100), bottom * (1 + bt / 100)),
            )
        ),
    )


def evaluate_divider_upper_clamp(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
) -> tuple[float, str | None]:
    """Compare the exact current bound against the reviewed clamp limit."""
    clamp, source = requirement.upper_clamp, requirement.source_resistance
    if clamp is None or source is None:
        raise ValueError("Incomplete divider clamp requirements")
    top, bottom = requirement.upper_resistor.reference, requirement.lower_resistor.reference
    current = requirement.input_current
    exact = divider_upper_clamp_current(
        requirement.maximum_source_voltage_v,
        nominal[top],
        nominal[bottom],
        tolerances[top],
        tolerances[bottom],
        source.minimum_ohms,
        source.maximum_ohms,
        0 if current is None else current.minimum_a,
        clamp.minimum_clamp_v,
    )
    issue = (
        None
        if exact <= Fraction(str(clamp.maximum_injection_a))
        else ("Calculated positive-clamp injection exceeds authored target DC current limit")
    )
    return float(exact), issue
