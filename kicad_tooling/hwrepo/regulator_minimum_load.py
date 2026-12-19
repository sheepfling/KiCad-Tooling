"""Reviewed minimum output load for a conventional adjustable regulator."""

from decimal import Decimal
from fractions import Fraction

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel
from .regulator_divider_current import feedback_branch_current_ranges


class RegulatorMinimumLoadRequirement(StrictModel):
    """External load bounds exclude the mapped feedback divider."""

    minimum_external_load_a: NonNegativeMeasure
    maximum_external_load_a: NonNegativeMeasure
    required_minimum_output_load_a: NonNegativeMeasure
    maximum_allowed_output_load_a: ElectricalPositive | None = None
    maximum_load_basis: NonEmptyText | None = None
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "RegulatorMinimumLoadRequirement":
        if (self.maximum_allowed_output_load_a is None) != (self.maximum_load_basis is None):
            raise ValueError("Maximum output load and basis must be supplied together")
        if self.maximum_allowed_output_load_a is not None and (
            self.required_minimum_output_load_a > self.maximum_allowed_output_load_a
        ):
            raise ValueError("Regulator output-load limits are reversed")
        if self.minimum_external_load_a > self.maximum_external_load_a:
            raise ValueError("Regulator external load bounds are reversed")
        return self


def regulator_output_load_bounds(
    requirement: RegulatorMinimumLoadRequirement,
    reference_minimum_v: float,
    reference_maximum_v: float,
    upper: Decimal,
    lower: Decimal,
    upper_percent: float,
    lower_percent: float,
    current_minimum_a: float,
    current_maximum_a: float,
) -> tuple[Fraction, Fraction]:
    """Bound external load plus signed upper-divider current from the output."""
    upper_min, upper_max, _, _ = feedback_branch_current_ranges(
        reference_minimum_v,
        reference_maximum_v,
        upper,
        lower,
        upper_percent,
        lower_percent,
        current_minimum_a,
        current_maximum_a,
    )
    return (
        Fraction(str(requirement.minimum_external_load_a)) + upper_min,
        Fraction(str(requirement.maximum_external_load_a)) + upper_max,
    )


def minimum_load_is_insufficient(
    requirement: RegulatorMinimumLoadRequirement, bounds: tuple[Fraction, Fraction]
) -> bool:
    return bounds[0] < Fraction(str(requirement.required_minimum_output_load_a))


def maximum_load_is_exceeded(
    requirement: RegulatorMinimumLoadRequirement, bounds: tuple[Fraction, Fraction]
) -> bool:
    """Compare the upper load endpoint with the optional reviewed ceiling."""
    limit = requirement.maximum_allowed_output_load_a
    return limit is not None and bounds[1] > Fraction(str(limit))
