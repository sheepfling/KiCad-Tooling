"""Reviewed linear-regulator input headroom requirements."""

from decimal import Decimal
from fractions import Fraction

from pydantic import model_validator

from .model_primitives import (
    ElectricalPositive,
    NetName,
    NonEmptyText,
    NonNegativeMeasure,
    Reference,
    StrictModel,
)


class RegulatorHeadroomRequirement(StrictModel):
    """Explicit input supply and worst-case dropout for the reviewed load conditions."""

    input_pin: Reference
    expected_input_pin_function: NonEmptyText
    input_net: NetName
    minimum_input_v: ElectricalPositive
    maximum_input_v: ElectricalPositive
    maximum_operating_input_v: ElectricalPositive | None = None
    operating_limit_basis: NonEmptyText | None = None
    maximum_dropout_v: NonNegativeMeasure
    required_margin_v: NonNegativeMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_supply(self) -> "RegulatorHeadroomRequirement":
        if (self.maximum_operating_input_v is None) != (self.operating_limit_basis is None):
            raise ValueError(
                "Regulator operating voltage limit and basis must be supplied together"
            )
        if self.minimum_input_v > self.maximum_input_v:
            raise ValueError("Regulator input voltage bounds are reversed")
        return self


def regulator_headroom_margin(
    requirement: RegulatorHeadroomRequirement, maximum_output: Fraction | Decimal
) -> Fraction:
    """Minimum input minus maximum setpoint and reviewed maximum dropout."""
    return (
        Fraction(str(requirement.minimum_input_v))
        - Fraction(maximum_output)
        - Fraction(str(requirement.maximum_dropout_v))
    )


def regulator_input_limit_exceeded(requirement: RegulatorHeadroomRequirement) -> bool:
    """Compare the reviewed maximum supply against the operating voltage ceiling."""
    return requirement.maximum_operating_input_v is not None and Fraction(
        str(requirement.maximum_input_v)
    ) > Fraction(str(requirement.maximum_operating_input_v))
