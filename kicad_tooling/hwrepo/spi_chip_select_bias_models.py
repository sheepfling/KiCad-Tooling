"""Project-authored SPI chip-select pull-up expectations."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Field, model_validator

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .model_primitives import (
    ElectricalPositive,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    ResistorReference,
    StrictModel,
)


class SpiChipSelectPullupRequirement(StrictModel):
    """Expected fitted resistor path for a complete active-low endpoint group."""

    id: Identifier
    bus_id: Identifier
    signal_net: NetName
    endpoint_pins: tuple[Reference, ...]
    resistor_references: tuple[ResistorReference, ...]
    rail_net: NetName
    minimum_resistance_ohms: ElectricalPositive
    maximum_resistance_ohms: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def valid_path_contract(self) -> SpiChipSelectPullupRequirement:
        if not self.endpoint_pins:
            raise ValueError("SPI chip-select pull-up requirements need endpoint pins")
        if any("." not in pin for pin in self.endpoint_pins):
            raise ValueError("SPI chip-select pull-up endpoint pins must use COMPONENT.PIN form")
        if len({pin.casefold() for pin in self.endpoint_pins}) != len(self.endpoint_pins):
            raise ValueError("SPI chip-select pull-up endpoint pins must be unique")
        if not self.resistor_references:
            raise ValueError("SPI chip-select pull-up requirements need a resistor path")
        if len({reference.casefold() for reference in self.resistor_references}) != len(
            self.resistor_references
        ):
            raise ValueError("SPI chip-select pull-up path references must be unique")
        if self.signal_net.casefold() == self.rail_net.casefold():
            raise ValueError("SPI chip-select pull-up signal and rail nets must differ")
        if self.minimum_resistance_ohms > self.maximum_resistance_ohms:
            raise ValueError("SPI chip-select pull-up resistance bounds are reversed")
        return self


class SpiChipSelectPullupAnalysis(StrictModel):
    """Exact authored pull-up path expectations for selected SPI chip-selects."""

    mode: Literal["required"] = "required"
    requirements: tuple[SpiChipSelectPullupRequirement, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_requirements(self) -> SpiChipSelectPullupAnalysis:
        ids = [item.id.casefold() for item in self.requirements]
        if len(ids) != len(set(ids)):
            raise ValueError("SPI chip-select pull-up requirement IDs must be unique")
        keys = [
            (
                item.bus_id.casefold(),
                item.signal_net.casefold(),
                tuple(sorted(pin.casefold() for pin in item.endpoint_pins)),
                tuple(reference.casefold() for reference in item.resistor_references),
            )
            for item in self.requirements
        ]
        if len(keys) != len(set(keys)):
            raise ValueError("SPI chip-select pull-up requirements must be unique")
        return self


SpiChipSelectPullupDisposition: TypeAlias = Annotated[
    SpiChipSelectPullupAnalysis | AnalysisPending | AnalysisNotApplicable,
    Field(discriminator="mode"),
]
