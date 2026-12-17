"""Exact project-authored passive discharge resistor identity."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, Identifier, NonEmptyText, Reference, StrictModel


class CapacitorDischargeResistor(StrictModel):
    """One fitted resistor directly across the reviewed capacitor terminals."""

    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    expected_part_id: Identifier
    pins: Annotated[tuple[Reference, Reference], Field(min_length=2, max_length=2)]
    minimum_nominal_ohm: ElectricalPositive | None = None
    maximum_nominal_ohm: ElectricalPositive | None = None
    value_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def distinct_pins(self) -> "CapacitorDischargeResistor":
        if len({pin.casefold() for pin in self.pins}) != 2 or any(
            "." not in pin or pin.rpartition(".")[0].casefold() != self.reference.casefold()
            for pin in self.pins
        ):
            raise ValueError("Discharge resistor pins must be distinct and belong to the resistor")
        bounds = (self.minimum_nominal_ohm, self.maximum_nominal_ohm, self.value_basis)
        if any(value is not None for value in bounds) and any(value is None for value in bounds):
            raise ValueError("Nominal resistance bounds require both values and a basis")
        if (
            self.minimum_nominal_ohm is not None
            and self.maximum_nominal_ohm is not None
            and self.minimum_nominal_ohm > self.maximum_nominal_ohm
        ):
            raise ValueError("Nominal resistance bounds must be ordered")
        if self.expected_symbol.casefold() != "device:r":
            raise ValueError("Discharge path requires an exact Device:R symbol")
        return self
