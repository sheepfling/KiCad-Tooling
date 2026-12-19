"""Reviewed power-off reverse-voltage limits for a mapped linear regulator."""

from fractions import Fraction

from pydantic import model_validator

from .model_primitives import NonEmptyText, NonNegativeMeasure, StrictModel


class RegulatorReverseBiasRequirement(StrictModel):
    """Worst-case simultaneous output and input voltages in a reviewed off state."""

    maximum_off_output_v: NonNegativeMeasure
    minimum_off_input_v: NonNegativeMeasure
    maximum_reverse_voltage_v: NonNegativeMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def meaningful_limit(self) -> "RegulatorReverseBiasRequirement":
        if self.maximum_reverse_voltage_v == 0 and self.maximum_off_output_v == 0:
            raise ValueError("Reverse-bias screen requires a nonzero output or voltage allowance")
        return self


def regulator_reverse_voltage(requirement: RegulatorReverseBiasRequirement) -> Fraction:
    """Bound positive output-to-input voltage under the authored off-state conditions."""
    return max(
        Fraction(0),
        Fraction(str(requirement.maximum_off_output_v))
        - Fraction(str(requirement.minimum_off_input_v)),
    )


def regulator_reverse_limit_exceeded(requirement: RegulatorReverseBiasRequirement) -> bool:
    """Compare the reverse bias with its reviewed allowable limit."""
    return regulator_reverse_voltage(requirement) > Fraction(
        str(requirement.maximum_reverse_voltage_v)
    )
