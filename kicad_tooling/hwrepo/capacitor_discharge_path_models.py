"""Exact project-authored passive discharge resistor identity."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Identifier, NonEmptyText, Reference, StrictModel


class CapacitorDischargeResistor(StrictModel):
    """One fitted resistor directly across the reviewed capacitor terminals."""

    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    expected_part_id: Identifier
    pins: Annotated[tuple[Reference, Reference], Field(min_length=2, max_length=2)]

    @model_validator(mode="after")
    def distinct_pins(self) -> "CapacitorDischargeResistor":
        if len({pin.casefold() for pin in self.pins}) != 2 or any(
            "." not in pin or pin.rpartition(".")[0].casefold() != self.reference.casefold()
            for pin in self.pins
        ):
            raise ValueError("Discharge resistor pins must be distinct and belong to the resistor")
        if self.expected_symbol.casefold() != "device:r":
            raise ValueError("Discharge path requires an exact Device:R symbol")
        return self
