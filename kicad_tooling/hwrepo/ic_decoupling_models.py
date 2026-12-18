"""Project-authored nominal decoupling requirements for exact IC power pins."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .ic_capacitance_bounds import IcCapacitanceBounds
from .ic_capacitor_voltage_envelope import IcCapacitorVoltageEnvelope
from .ic_decoupling_identity import validate_ic_decoupling_identities
from .model_primitives import (
    CapacitancePf,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    StrictModel,
)


class IcDecouplingCapacitorRequirement(StrictModel):
    """One exact two-pin capacitor expected across an IC rail and its return."""

    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    power_pin: Reference
    return_pin: Reference
    retained_capacitance_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)] = 1.0
    capacitance_bounds: IcCapacitanceBounds | None = None
    expected_part_id: Identifier | None = None
    voltage_envelope: IcCapacitorVoltageEnvelope | None = None
    expected_power_function: NonEmptyText | None = None
    expected_return_function: NonEmptyText | None = None

    @model_validator(mode="after")
    def pins_belong_to_capacitor(self) -> IcDecouplingCapacitorRequirement:
        if self.voltage_envelope is not None and self.expected_part_id is None:
            raise ValueError("A voltage envelope requires an exact capacitor part ID")
        if self.capacitance_bounds is not None and self.retained_capacitance_fraction != 1:
            raise ValueError(
                "Use either a combined retention fraction or separate capacitance bounds"
            )
        prefix = f"{self.reference}.".casefold()
        if any(not pin.casefold().startswith(prefix) for pin in (self.power_pin, self.return_pin)):
            raise ValueError("Decoupling-capacitor pins must belong to the declared component")
        if self.power_pin.casefold() == self.return_pin.casefold():
            raise ValueError("Decoupling-capacitor power and return pins must differ")
        return self


class IcDecouplingRequirement(StrictModel):
    """Reviewed nominal-capacitance minimum for one exact IC supply pin."""

    id: Identifier
    basis: NonEmptyText
    ic_reference: Identifier
    expected_ic_value: NonEmptyText
    expected_ic_symbol: NonEmptyText
    expected_ic_footprint: NonEmptyText
    power_pin: Reference
    power_net: NetName
    return_net: NetName
    minimum_total_capacitance_pf: CapacitancePf
    capacitors: Annotated[tuple[IcDecouplingCapacitorRequirement, ...], Field(min_length=1)]
    expected_ic_part_id: Identifier | None = None
    expected_power_function: NonEmptyText | None = None
    return_pin: Reference | None = None
    expected_return_function: NonEmptyText | None = None
    expected_return_type: Literal["power_in", "power_out", "passive"] | None = None

    @model_validator(mode="after")
    def exact_unique_power_pin_and_capacitors(self) -> IcDecouplingRequirement:
        if (
            self.expected_return_function is not None or self.expected_return_type is not None
        ) and self.return_pin is None:
            raise ValueError("A reviewed IC return function requires a return pin")
        if self.return_pin is not None and (
            not self.return_pin.casefold().startswith(f"{self.ic_reference}.".casefold())
            or self.return_pin.casefold() == self.power_pin.casefold()
        ):
            raise ValueError(
                "Mapped IC return pin must be a distinct pin of the declared component"
            )
        if not self.power_pin.casefold().startswith(f"{self.ic_reference}.".casefold()):
            raise ValueError("Mapped IC power pin must belong to the declared component")
        if self.power_net.casefold() == self.return_net.casefold():
            raise ValueError("Mapped IC power and return nets must differ")
        references = tuple(item.reference.casefold() for item in self.capacitors)
        pins = tuple(
            pin.casefold() for item in self.capacitors for pin in (item.power_pin, item.return_pin)
        )
        if self.ic_reference.casefold() in references:
            raise ValueError("The IC cannot also be a mapped decoupling capacitor")
        if len(set(references)) != len(references):
            raise ValueError("Mapped decoupling capacitor references must be unique")
        if len(set(pins)) != len(pins):
            raise ValueError("Mapped decoupling capacitor pins must be unique")
        return self


class IcDecouplingExclusion(StrictModel):
    """Reviewed reason for excluding an IC supply pin from decoupling requirements."""

    pin: Reference
    expected_function: NonEmptyText
    basis: NonEmptyText


class IcDecouplingDeviceExclusion(StrictModel):
    """Reviewed exclusion of one exact IC from the decoupling inventory."""

    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    basis: NonEmptyText
    expected_part_id: Identifier | None = None
    expected_value: NonEmptyText | None = None

    @model_validator(mode="after")
    def require_device_identity(self) -> IcDecouplingDeviceExclusion:
        if self.expected_part_id is None and self.expected_value is None:
            raise ValueError("An IC exclusion requires an expected value or exact part ID")
        return self


class IcDecouplingMap(StrictModel):
    """Exact, source-backed IC decoupling minimums authored by the project."""

    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[IcDecouplingRequirement, ...], Field(min_length=1)]
    excluded_pins: tuple[IcDecouplingExclusion, ...] = ()
    review_all_ics: bool = False
    excluded_ics: tuple[IcDecouplingDeviceExclusion, ...] = ()

    @model_validator(mode="after")
    def unique_requirements_and_components(self) -> IcDecouplingMap:
        validate_ic_decoupling_identities(self.requirements)
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("IC decoupling requirement IDs must be unique")
        pins = tuple(
            (item.ic_reference.casefold(), item.power_pin.casefold()) for item in self.requirements
        )
        if len(set(pins)) != len(pins):
            raise ValueError("An IC power pin can appear in only one decoupling requirement")
        excluded_ics = tuple(item.reference.casefold() for item in self.excluded_ics)
        mapped_ics = {item.ic_reference.casefold() for item in self.requirements}
        if self.excluded_ics and not self.review_all_ics:
            raise ValueError("IC exclusions require review_all_ics")
        if len(set(excluded_ics)) != len(excluded_ics) or set(excluded_ics).intersection(
            mapped_ics
        ):
            raise ValueError("Excluded ICs must be unique and cannot be mapped")
        exclusions = tuple(item.pin.casefold() for item in self.excluded_pins)
        if len(set(exclusions)) != len(exclusions) or set(exclusions).intersection(
            pin for _, pin in pins
        ):
            raise ValueError("Excluded IC supply pins must be unique and cannot be mapped")
        references = {item.ic_reference.casefold() for item in self.requirements}
        if any("." not in pin or pin.rsplit(".", 1)[0] not in references for pin in exclusions):
            raise ValueError("Excluded pins must belong to a mapped IC")
        capacitor_references = tuple(
            capacitor.reference.casefold()
            for item in self.requirements
            for capacitor in item.capacitors
        )
        if len(set(capacitor_references)) != len(capacitor_references):
            raise ValueError("A decoupling capacitor can appear in only one requirement")
        return self
