"""Project-authored exact transformer winding pin groups."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import Identifier, NonEmptyText, StrictModel


class TransformerWindingMapPin(StrictModel):
    """One exact native pin signature in a mapped transformer winding."""

    number: NonEmptyText
    function: NonEmptyText
    electrical_type: NonEmptyText


class TransformerWindingMapSide(StrictModel):
    """One project-named electrical side and its complete winding pins."""

    id: Identifier
    pins: Annotated[tuple[TransformerWindingMapPin, ...], Field(min_length=2)]

    @model_validator(mode="after")
    def unique_pin_numbers(self) -> TransformerWindingMapSide:
        numbers = tuple(item.number.casefold() for item in self.pins)
        if len(set(numbers)) != len(numbers):
            raise ValueError("Transformer winding-map side pin numbers must be unique")
        return self


class TransformerWindingMapRequirement(StrictModel):
    """Exact fitted component identity and all pin groups used for review."""

    id: Identifier
    reference: Identifier
    expected_value: NonEmptyText
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    expected_part_id: Identifier
    sides: Annotated[tuple[TransformerWindingMapSide, ...], Field(min_length=2)]
    basis: NonEmptyText

    @model_validator(mode="after")
    def complete_unique_pin_groups(self) -> TransformerWindingMapRequirement:
        side_ids = tuple(item.id.casefold() for item in self.sides)
        if len(set(side_ids)) != len(side_ids):
            raise ValueError("Transformer winding-map side IDs must be unique")
        pins = tuple(pin.number.casefold() for side in self.sides for pin in side.pins)
        if len(set(pins)) != len(pins):
            raise ValueError("A transformer pin can belong to only one mapped side")
        if self.expected_symbol.casefold() == "transformer:transf1":
            raise ValueError(
                "Transformer:TRANSF1 is already covered by the native winding-group rule"
            )
        return self


class TransformerWindingMap(StrictModel):
    """Reviewed pin groups for custom transformer symbols in one design."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: Annotated[tuple[TransformerWindingMapRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_requirements(self) -> TransformerWindingMap:
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Transformer winding-map IDs must be unique")
        if len({item.reference.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Each transformer reference can have one winding-map entry")
        return self
