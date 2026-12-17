"""Shared reviewed split-termination capacitor requirements."""

from __future__ import annotations

from pydantic import model_validator

from .model_primitives import (
    CapacitancePf,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    StrictModel,
)


class SplitTerminationCapacitorRequirement(StrictModel):
    """Reviewed identity, pins, and nominal value for a split-termination capacitor."""

    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    midpoint_pin: Reference
    reference_pin: Reference
    reference_net: NetName
    minimum_nominal_capacitance_pf: CapacitancePf
    maximum_nominal_capacitance_pf: CapacitancePf

    @model_validator(mode="after")
    def exact_component_pins_and_range(self) -> SplitTerminationCapacitorRequirement:
        for pin in (self.midpoint_pin, self.reference_pin):
            owner, separator, number = pin.rpartition(".")
            if not separator or not number or owner.casefold() != self.reference.casefold():
                raise ValueError(
                    "Split termination midpoint-capacitor pins must belong to the declared component"
                )
        if self.midpoint_pin.casefold() == self.reference_pin.casefold():
            raise ValueError("Split termination midpoint-capacitor pins must differ")
        if self.maximum_nominal_capacitance_pf < self.minimum_nominal_capacitance_pf:
            raise ValueError(
                "Split termination midpoint-capacitor nominal capacitance range is reversed"
            )
        return self
