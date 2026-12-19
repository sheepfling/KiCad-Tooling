"""Source-current bounds for single ideal RC filter faults."""

from fractions import Fraction
from itertools import product
from typing import TYPE_CHECKING

from pydantic import model_validator

from .model_primitives import FiniteMeasure, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from .rc_filter_faults import RcFaultLimits
    from .rc_filter_models import RcFilterTerminations


class RcFaultSourceCurrentLimits(StrictModel):
    """Reviewed signed source-current window during a single fault."""

    minimum_a: FiniteMeasure
    maximum_a: FiniteMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "RcFaultSourceCurrentLimits":
        if self.minimum_a > self.maximum_a:
            raise ValueError("RC fault source current window is reversed")
        return self


def rc_fault_source_current_bounds(
    resistance: Fraction,
    tolerance_percent: float,
    term: "RcFilterTerminations",
    limits: "RcFaultLimits",
) -> tuple[Fraction, Fraction]:
    """Bound source current across all four faults, positive into the filter."""
    tol = Fraction(str(tolerance_percent)) / 100
    rslo, rshi, rllo, rlhi, vlo, vhi = (
        Fraction(str(value))
        for value in (
            term.source_minimum_ohms,
            term.source_maximum_ohms,
            term.load_minimum_ohms,
            term.load_maximum_ohms,
            limits.input_minimum_v,
            limits.input_maximum_v,
        )
    )
    if not (
        resistance > 0 and 0 <= tol < 1 and 0 <= rslo <= rshi and 0 < rllo <= rlhi and vlo <= vhi
    ):
        raise ValueError("Invalid RC fault source-current bounds")
    currents = [Fraction(0)]
    for voltage, series, source, load in product(
        (vlo, vhi), (resistance * (1 - tol), resistance * (1 + tol)), (rslo, rshi), (rllo, rlhi)
    ):
        currents.extend(
            (
                voltage / (source + load),
                voltage / (source + series + load),
                voltage / (source + series),
            )
        )
    return min(currents), max(currents)


def rc_fault_source_current_issue(
    bounds: tuple[Fraction, Fraction], limits: RcFaultSourceCurrentLimits
) -> str | None:
    low, high = bounds
    if low < Fraction(str(limits.minimum_a)) or high > Fraction(str(limits.maximum_a)):
        return "RC fault source current is outside authored target"
    return None
