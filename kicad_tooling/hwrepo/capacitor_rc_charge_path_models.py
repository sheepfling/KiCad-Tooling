"""Authored series resistor for a passive capacitor charge path."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import (
    ElectricalPositive,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    StrictModel,
)


class CapacitorChargeResistor(StrictModel):
    """Exact fitted resistor between source and capacitor nodes."""

    reference: Identifier
    expected_footprint: NonEmptyText
    expected_part_id: Identifier
    pins: Annotated[tuple[Reference, Reference], Field(min_length=2, max_length=2)]
    nets: Annotated[tuple[NetName, NetName], Field(min_length=2, max_length=2)]
    minimum_nominal_ohm: ElectricalPositive | None = None
    maximum_nominal_ohm: ElectricalPositive | None = None
    value_basis: NonEmptyText | None = None
    tolerance_fraction: float | None = Field(default=None, ge=0, lt=1, allow_inf_nan=False)
    tolerance_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def distinct_endpoints(self) -> "CapacitorChargeResistor":
        bounds = (self.minimum_nominal_ohm, self.maximum_nominal_ohm, self.value_basis)
        if any(value is not None for value in bounds) and any(value is None for value in bounds):
            raise ValueError("Charge nominal resistance bounds require both values and a basis")
        if (
            self.minimum_nominal_ohm is not None
            and self.maximum_nominal_ohm is not None
            and self.minimum_nominal_ohm > self.maximum_nominal_ohm
        ):
            raise ValueError("Charge nominal resistance bounds must be ordered")
        if (self.tolerance_fraction is None) != (self.tolerance_basis is None):
            raise ValueError("Charge resistance tolerance requires its reviewed basis")
        if self.tolerance_fraction is not None and self.minimum_nominal_ohm is None:
            raise ValueError("Charge resistance tolerance requires nominal bounds")
        if (self.tolerance_fraction is None) != (self.tolerance_basis is None):
            raise ValueError("Charge resistor tolerance requires a fraction and basis")
        if len(set(self.nets)) != 2 or len({pin.casefold() for pin in self.pins}) != 2:
            raise ValueError("Charge resistor requires distinct nets and pins")
        if any(pin.rpartition(".")[0].casefold() != self.reference.casefold() for pin in self.pins):
            raise ValueError("Charge resistor pins must belong to its reference")
        return self
