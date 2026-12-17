"""Project-reviewed individual resistor tolerance bounds."""

from fractions import Fraction
from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Identifier, NonEmptyText, StrictModel


class ResistorTolerance(StrictModel):
    reference: Identifier
    fraction: Annotated[float, Field(ge=0, lt=1, allow_inf_nan=False)]
    basis: NonEmptyText
    expected_part_id: Identifier | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    expected_footprint: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    temperature_coefficient_ppm_per_c: Annotated[
        float | None, Field(ge=0, allow_inf_nan=False, exclude_if=lambda value: value is None)
    ] = None
    maximum_temperature_excursion_c: Annotated[
        float | None, Field(ge=0, allow_inf_nan=False, exclude_if=lambda value: value is None)
    ] = None
    temperature_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    allowable_power_w: Annotated[
        float | None, Field(gt=0, allow_inf_nan=False, exclude_if=lambda value: value is None)
    ] = None
    power_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda value: value is None)

    allowable_voltage_v: Annotated[
        float | None, Field(gt=0, allow_inf_nan=False, exclude_if=lambda value: value is None)
    ] = None
    voltage_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda value: value is None)

    allowable_current_a: Annotated[
        float | None, Field(gt=0, allow_inf_nan=False, exclude_if=lambda value: value is None)
    ] = None
    current_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def complete_identity(self) -> "ResistorTolerance":
        if (self.expected_part_id is None) != (self.expected_footprint is None):
            raise ValueError("Tolerance identity requires both part ID and footprint")
        thermal = (
            self.temperature_coefficient_ppm_per_c,
            self.maximum_temperature_excursion_c,
            self.temperature_basis,
        )
        if any(value is not None for value in thermal) and any(value is None for value in thermal):
            raise ValueError("Temperature tolerance requires coefficient, excursion and basis")
        if (self.allowable_power_w is None) != (self.power_basis is None):
            raise ValueError("Resistor power allowance requires a basis")
        if (self.allowable_voltage_v is None) != (self.voltage_basis is None):
            raise ValueError("Resistor voltage allowance requires a basis")
        if (self.allowable_current_a is None) != (self.current_basis is None):
            raise ValueError("Resistor current allowance requires a basis")
        if self.minimum_fractional_resistance_loss() >= 1:
            raise ValueError("Combined resistance decrease must be below one")
        return self

    def minimum_fractional_resistance_loss(self) -> Fraction:
        """Return the additive loss relative to the reviewed reference resistance."""
        loss = Fraction(str(self.fraction))
        if (
            self.temperature_coefficient_ppm_per_c is not None
            and self.maximum_temperature_excursion_c is not None
        ):
            loss += (
                Fraction(str(self.temperature_coefficient_ppm_per_c))
                * Fraction(str(self.maximum_temperature_excursion_c))
                / 1_000_000
            )
        return loss


def validate_resistor_tolerances(tolerances: tuple[ResistorTolerance, ...]) -> None:
    if len({item.reference.casefold() for item in tolerances}) != len(tolerances):
        raise ValueError("Resistor tolerance references must be unique")
