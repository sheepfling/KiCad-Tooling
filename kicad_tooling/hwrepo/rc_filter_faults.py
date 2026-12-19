"""Single-component ideal DC faults in a terminated first-order RC filter."""

from __future__ import annotations

from fractions import Fraction
from itertools import product
from typing import TYPE_CHECKING, Literal

from pydantic import model_validator

from .model_primitives import FiniteMeasure, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from .rc_filter_models import RcFilterRequirement, RcFilterTerminations

RcFault = Literal["resistor_open", "resistor_short", "capacitor_open", "capacitor_short"]


class RcFaultLimits(StrictModel):
    """Reviewed DC output window under any single ideal component fault."""

    input_minimum_v: FiniteMeasure
    input_maximum_v: FiniteMeasure
    minimum_output_v: FiniteMeasure
    maximum_output_v: FiniteMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> RcFaultLimits:
        if (
            self.input_minimum_v > self.input_maximum_v
            or self.minimum_output_v > self.maximum_output_v
        ):
            raise ValueError("RC fault voltage windows must be ordered")
        return self


class RcFaultResult(StrictModel):
    fault: RcFault
    minimum_output_v: FiniteMeasure
    maximum_output_v: FiniteMeasure


def rc_fault_dc_bounds(
    resistance: float | Fraction,
    tolerance_percent: float,
    term: RcFilterTerminations,
    limits: RcFaultLimits,
) -> dict[RcFault, tuple[Fraction, Fraction]]:
    """Calculate unloaded-capacitor DC limits with independent resistive bounds."""
    r, tol, rslo, rshi, rllo, rlhi, vlo, vhi = (
        Fraction(str(value))
        for value in (
            resistance,
            tolerance_percent,
            term.source_minimum_ohms,
            term.source_maximum_ohms,
            term.load_minimum_ohms,
            term.load_maximum_ohms,
            limits.input_minimum_v,
            limits.input_maximum_v,
        )
    )
    if not (r > 0 and 0 <= tol < 100 and 0 <= rslo <= rshi and 0 < rllo <= rlhi and vlo <= vhi):
        raise ValueError("Invalid RC fault bounds")
    values: dict[RcFault, list[Fraction]] = {
        "resistor_open": [],
        "resistor_short": [],
        "capacitor_open": [],
        "capacitor_short": [],
    }
    for v, series, source, load in product(
        (vlo, vhi), (r * (1 - tol / 100), r * (1 + tol / 100)), (rslo, rshi), (rllo, rlhi)
    ):
        values["resistor_open"].append(Fraction(0))
        values["resistor_short"].append(v * load / (source + load))
        values["capacitor_open"].append(v * load / (source + series + load))
        values["capacitor_short"].append(Fraction(0))
    return {fault: (min(bounds), max(bounds)) for fault, bounds in values.items()}


def evaluate_rc_faults(
    requirement: RcFilterRequirement, resistance: Fraction | None, incomplete: bool
) -> tuple[tuple[RcFaultResult, ...], str | None, bool]:
    limits, term, tolerance = (
        requirement.fault_limits,
        requirement.terminations,
        requirement.resistor_tolerance_percent,
    )
    if limits is None or incomplete or resistance is None:
        return (), None, True
    if term is None or tolerance is None:
        return (), "RC fault screen requires reviewed terminations and resistance tolerance", False
    try:
        bounds = rc_fault_dc_bounds(resistance, tolerance, term, limits)
        results = tuple(
            RcFaultResult(fault=fault, minimum_output_v=float(low), maximum_output_v=float(high))
            for fault, (low, high) in bounds.items()
        )
    except (ValueError, OverflowError):
        return (), "RC fault bounds exceed supported numeric range", False
    issues = [
        fault
        for fault, (low, high) in bounds.items()
        if low < Fraction(str(limits.minimum_output_v))
        or high > Fraction(str(limits.maximum_output_v))
    ]
    return (
        results,
        ("RC single-fault output is outside authored target: " + ", ".join(issues))
        if issues
        else None,
        True,
    )
