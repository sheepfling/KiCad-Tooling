"""Project-reviewed individual resistor tolerance bounds."""

from typing import Annotated

from pydantic import Field

from .model_primitives import Identifier, NonEmptyText, StrictModel


class ResistorTolerance(StrictModel):
    reference: Identifier
    fraction: Annotated[float, Field(ge=0, lt=1, allow_inf_nan=False)]
    basis: NonEmptyText


def validate_resistor_tolerances(tolerances: tuple[ResistorTolerance, ...]) -> None:
    if len({item.reference.casefold() for item in tolerances}) != len(tolerances):
        raise ValueError("Resistor tolerance references must be unique")
