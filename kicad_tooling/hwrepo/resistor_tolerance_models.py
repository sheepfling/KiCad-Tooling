"""Project-reviewed individual resistor tolerance bounds."""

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

    @model_validator(mode="after")
    def complete_identity(self) -> "ResistorTolerance":
        if (self.expected_part_id is None) != (self.expected_footprint is None):
            raise ValueError("Tolerance identity requires both part ID and footprint")
        return self


def validate_resistor_tolerances(tolerances: tuple[ResistorTolerance, ...]) -> None:
    if len({item.reference.casefold() for item in tolerances}) != len(tolerances):
        raise ValueError("Resistor tolerance references must be unique")
