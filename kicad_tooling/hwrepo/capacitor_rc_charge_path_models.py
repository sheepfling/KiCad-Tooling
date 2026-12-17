"""Authored series resistor for a passive capacitor charge path."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel


class CapacitorChargeResistor(StrictModel):
    """Exact fitted resistor between source and capacitor nodes."""

    reference: Identifier
    expected_footprint: NonEmptyText
    expected_part_id: Identifier
    pins: Annotated[tuple[Reference, Reference], Field(min_length=2, max_length=2)]
    nets: Annotated[tuple[NetName, NetName], Field(min_length=2, max_length=2)]
    tolerance_fraction: float | None = Field(default=None, ge=0, lt=1, allow_inf_nan=False)
    tolerance_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def distinct_endpoints(self) -> "CapacitorChargeResistor":
        if (self.tolerance_fraction is None) != (self.tolerance_basis is None):
            raise ValueError("Charge resistor tolerance requires a fraction and basis")
        if len(set(self.nets)) != 2 or len({pin.casefold() for pin in self.pins}) != 2:
            raise ValueError("Charge resistor requires distinct nets and pins")
        if any(pin.rpartition(".")[0].casefold() != self.reference.casefold() for pin in self.pins):
            raise ValueError("Charge resistor pins must belong to its reference")
        return self
