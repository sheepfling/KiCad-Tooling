"""Single-resistor open and short DC screens for mapped signal dividers."""

from __future__ import annotations

from fractions import Fraction
from itertools import product
from typing import TYPE_CHECKING, Literal

from pydantic import model_validator

from .model_primitives import FiniteMeasure, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from collections.abc import Mapping
    from decimal import Decimal

    from .signal_divider_models import SignalDividerRequirement


class SignalDividerFaultLimits(StrictModel):
    """Reviewed receiver voltage window during any single resistor fault."""

    minimum_input_v: FiniteMeasure
    maximum_input_v: FiniteMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_window(self) -> SignalDividerFaultLimits:
        if self.minimum_input_v > self.maximum_input_v:
            raise ValueError("Divider fault voltage window is reversed")
        return self


DividerFault = Literal["upper_open", "upper_short", "lower_open", "lower_short"]


class SignalDividerFaultResult(StrictModel):
    """Bounded receiver input voltage for one ideal open or short."""

    fault: DividerFault
    minimum_input_v: FiniteMeasure
    maximum_input_v: FiniteMeasure


def divider_single_fault_bounds(
    voltage: tuple[float, float],
    top: float | Decimal,
    bottom: float | Decimal,
    tolerances: tuple[float, float],
    source: tuple[float, float],
    current: tuple[float, float],
) -> dict[DividerFault, tuple[Fraction, Fraction]]:
    """Evaluate independent DC corners for four ideal single faults."""
    lo, hi, rt, rb, tt, bt, rslo, rshi, ilo, ihi = (
        Fraction(str(value)) for value in (*voltage, top, bottom, *tolerances, *source, *current)
    )
    if not (
        0 <= lo <= hi
        and rt > 0
        and rb > 0
        and 0 <= tt < 100
        and 0 <= bt < 100
        and 0 <= rslo <= rshi
        and ilo <= ihi
    ):
        raise ValueError("Invalid divider fault bounds")
    tops = (rt * (1 - tt / 100), rt * (1 + tt / 100))
    bottoms = (rb * (1 - bt / 100), rb * (1 + bt / 100))
    values: dict[DividerFault, list[Fraction]] = {
        "upper_open": [],
        "upper_short": [],
        "lower_open": [],
        "lower_short": [],
    }
    for v, upper, lower, rs, load in product((lo, hi), tops, bottoms, (rslo, rshi), (ilo, ihi)):
        values["upper_open"].append(-load * lower)
        values["upper_short"].append((v - load * rs) * lower / (rs + lower))
        values["lower_open"].append(v - load * (rs + upper))
        values["lower_short"].append(Fraction(0))
    return {fault: (min(bounds), max(bounds)) for fault, bounds in values.items()}


def evaluate_divider_faults(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
) -> tuple[tuple[SignalDividerFaultResult, ...], tuple[str, ...]]:
    """Compare exact single-fault bounds with the authored receiver window."""
    limits, source, current = (
        requirement.fault_limits,
        requirement.source_resistance,
        requirement.input_current,
    )
    if limits is None or source is None:
        raise ValueError("Incomplete divider fault requirements")
    top, bottom = requirement.upper_resistor.reference, requirement.lower_resistor.reference
    bounds = divider_single_fault_bounds(
        (requirement.minimum_source_voltage_v, requirement.maximum_source_voltage_v),
        nominal[top],
        nominal[bottom],
        (tolerances[top], tolerances[bottom]),
        (source.minimum_ohms, source.maximum_ohms),
        (0, 0) if current is None else (current.minimum_a, current.maximum_a),
    )
    results = tuple(
        SignalDividerFaultResult(
            fault=fault, minimum_input_v=float(low), maximum_input_v=float(high)
        )
        for fault, (low, high) in bounds.items()
    )
    issues = tuple(
        f"Divider {fault} input voltage is outside authored target fault window"
        for fault, (low, high) in bounds.items()
        if low < Fraction(str(limits.minimum_input_v))
        or high > Fraction(str(limits.maximum_input_v))
    )
    return results, issues


def bounded_divider_faults(
    requirement: SignalDividerRequirement,
    nominal: Mapping[str, float | Decimal],
    tolerances: Mapping[str, float],
) -> tuple[tuple[SignalDividerFaultResult, ...], tuple[str, ...], bool]:
    """Return optional fault evidence or indicate unsupported bounds."""
    if requirement.fault_limits is None:
        return (), (), True
    try:
        results, issues = evaluate_divider_faults(requirement, nominal, tolerances)
        return results, issues, True
    except (KeyError, OverflowError, ValueError):
        return (), (), False
