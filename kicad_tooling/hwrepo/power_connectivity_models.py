"""Typed source and load membership requirements for named power rails."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel
from .native_pin_identity import is_native_pin_reference, native_pin_key
from .power_connectivity_identity import validate_direct_power_identities


class PowerPinSignatureRequirement(StrictModel):
    """Optional reviewed native function and electrical type for one exact pin."""

    pin: Reference
    function: NonEmptyText | None = None
    electrical_type: NonEmptyText | None = None

    @model_validator(mode="after")
    def require_signature(self) -> PowerPinSignatureRequirement:
        if not is_native_pin_reference(self.pin) or (
            self.function is None and self.electrical_type is None
        ):
            raise ValueError("Power pin signature requires an exact pin and a function or type")
        return self


class PowerPinEndpointRequirement(StrictModel):
    """Reviewed component identity and pins assigned to one authored rail role."""

    id: Identifier
    reference: Identifier
    symbol: NonEmptyText
    footprint: NonEmptyText
    pins: Annotated[tuple[Reference, ...], Field(min_length=1)]
    pin_signatures: tuple[PowerPinSignatureRequirement, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def endpoint_pins_are_local_and_unique(self) -> PowerPinEndpointRequirement:
        if any(
            pin.count(".") != 1 or pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
            for pin in self.pins
        ):
            raise ValueError("Power endpoint pins must name exact pins of the declared component")
        if len({native_pin_key(pin) for pin in self.pins}) != len(self.pins):
            raise ValueError("Power endpoint pins must be unique")
        signatures = [native_pin_key(item.pin) for item in self.pin_signatures]
        if len(set(signatures)) != len(signatures) or not set(signatures) <= {
            native_pin_key(pin) for pin in self.pins
        }:
            raise ValueError("Power pin signatures must uniquely name declared endpoint pins")
        return self


class PowerSourceGroupRequirement(StrictModel):
    id: Identifier
    basis: NonEmptyText
    selection: Literal["all", "any"]
    endpoints: Annotated[tuple[PowerPinEndpointRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_source_endpoints(self) -> PowerSourceGroupRequirement:
        if len({item.id.casefold() for item in self.endpoints}) != len(self.endpoints):
            raise ValueError("Power source endpoint IDs must be unique within a group")
        if len({item.reference.casefold() for item in self.endpoints}) != len(self.endpoints):
            raise ValueError("A power source group cannot repeat a component reference")
        return self


class PowerLoadConnectivityRequirement(StrictModel):
    id: Identifier
    basis: NonEmptyText
    endpoints: Annotated[tuple[PowerPinEndpointRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_load_endpoints(self) -> PowerLoadConnectivityRequirement:
        if len({item.id.casefold() for item in self.endpoints}) != len(self.endpoints):
            raise ValueError("Power load endpoint IDs must be unique within a load")
        if len({item.reference.casefold() for item in self.endpoints}) != len(self.endpoints):
            raise ValueError("A power load cannot repeat a component reference")
        return self


class PowerConnectivityRailRequirement(StrictModel):
    id: Identifier
    basis: NonEmptyText
    net: NetName
    require_pcb_copper: bool = Field(default=False, exclude_if=lambda value: not value)
    source_groups: Annotated[tuple[PowerSourceGroupRequirement, ...], Field(min_length=1)]
    loads: Annotated[tuple[PowerLoadConnectivityRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def distinct_rail_relationships(self) -> PowerConnectivityRailRequirement:
        if len({item.id.casefold() for item in self.source_groups}) != len(self.source_groups):
            raise ValueError("Power source group IDs must be unique within a rail")
        if len({item.id.casefold() for item in self.loads}) != len(self.loads):
            raise ValueError("Power load IDs must be unique within a rail")
        pins = [
            native_pin_key(pin)
            for group in self.source_groups
            for endpoint in group.endpoints
            for pin in endpoint.pins
        ]
        pins.extend(
            native_pin_key(pin)
            for load in self.loads
            for endpoint in load.endpoints
            for pin in endpoint.pins
        )
        if len(set(pins)) != len(pins):
            raise ValueError("A power endpoint pin cannot be assigned more than once per rail")
        return self


class PowerConnectivityAnalysis(StrictModel):
    """Project-authored source and load pin membership for named power rails."""

    mode: Literal["required"] = "required"
    basis: NonEmptyText
    rails: Annotated[tuple[PowerConnectivityRailRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_rails_and_endpoint_pins(self) -> PowerConnectivityAnalysis:
        validate_direct_power_identities(self.rails)
        if len({item.id.casefold() for item in self.rails}) != len(self.rails):
            raise ValueError("Power connectivity rail IDs must be unique")
        if len({item.net.casefold() for item in self.rails}) != len(self.rails):
            raise ValueError("Power connectivity rails must use distinct net names")
        pins = [
            native_pin_key(pin)
            for rail in self.rails
            for group in rail.source_groups
            for endpoint in group.endpoints
            for pin in endpoint.pins
        ]
        pins.extend(
            native_pin_key(pin)
            for rail in self.rails
            for load in rail.loads
            for endpoint in load.endpoints
            for pin in endpoint.pins
        )
        if len(set(pins)) != len(pins):
            raise ValueError("A power endpoint pin cannot be assigned to multiple rails or roles")
        return self
