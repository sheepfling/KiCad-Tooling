"""Reviewed current windows for conventional regulator feedback dividers."""

from decimal import Decimal
from fractions import Fraction
from itertools import product

from pydantic import model_validator

from .model_primitives import ElectricalPositive, FiniteMeasure, NonEmptyText, StrictModel
from .voltage_divider_math import feedback_exact_voltage_range


class RegulatorDividerCurrentLimits(StrictModel):
    """Signed upper and positive lower branch current windows."""

    upper_minimum_a: FiniteMeasure
    upper_maximum_a: FiniteMeasure
    lower_minimum_a: ElectricalPositive
    lower_maximum_a: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "RegulatorDividerCurrentLimits":
        if (
            self.upper_minimum_a > self.upper_maximum_a
            or self.lower_minimum_a > self.lower_maximum_a
        ):
            raise ValueError("Regulator divider current windows must be ordered")
        return self


def feedback_branch_current_ranges(
    reference_minimum_v: float,
    reference_maximum_v: float,
    upper_ohms: Decimal,
    lower_ohms: Decimal,
    upper_percent: float,
    lower_percent: float,
    current_minimum_a: float,
    current_maximum_a: float,
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """Return signed upper and lower branch current bounds into the FB node."""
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
    lo, hi, lower, tolerance, ilo, ihi = (
        Fraction(str(value))
        for value in (
            reference_minimum_v,
            reference_maximum_v,
            lower_ohms,
            lower_percent,
            current_minimum_a,
            current_maximum_a,
        )
    )
    currents = tuple(
        ref / resistance
        for ref, resistance in product(
            (lo, hi), (lower * (1 - tolerance / 100), lower * (1 + tolerance / 100))
        )
    )
    return min(currents) + ilo, max(currents) + ihi, min(currents), max(currents)
