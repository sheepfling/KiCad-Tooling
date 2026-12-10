"""Authored component and observed netlist contracts."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, NewType, Self

from pydantic import Field, StringConstraints, ValidationInfo, field_serializer, model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel
from .netlist_contract_inputs import NetlistRawValue, normalize_native_unconnected_nets

NativeLibraryName = NewType("NativeLibraryName", str)
NativeLibraryPartName = NewType("NativeLibraryPartName", str)
NativePinNumber = NewType("NativePinNumber", str)

_NonEmptyNativeText = StringConstraints(strip_whitespace=True, min_length=1)


class NativeLibraryPartIdentity(StrictModel):
    """Name one symbol part as KiCad identifies it in the library source."""

    library_name: Annotated[NativeLibraryName, _NonEmptyNativeText]
    part_name: Annotated[NativeLibraryPartName, _NonEmptyNativeText]

    def __hash__(self) -> int:
        return hash((self.library_name, self.part_name))


class NativeLibraryPinMetadata(StrictModel):
    """Preserve the authored function and electrical type for one library pin."""

    function: NonEmptyText | None = None
    electrical_type: NonEmptyText | None = None


class NativeLibraryPartPinIndex(StrictModel):
    """Index the declared pins for one native library part by pin number."""

    pins_by_number: Mapping[
        Annotated[NativePinNumber, _NonEmptyNativeText], NativeLibraryPinMetadata
    ]

    @model_validator(mode="after")
    def freeze_pin_metadata(self) -> Self:
        object.__setattr__(self, "pins_by_number", MappingProxyType(dict(self.pins_by_number)))
        return self

    @field_serializer("pins_by_number", mode="plain")
    def serialize_pins_by_number(
        self, value: Mapping[NativePinNumber, NativeLibraryPinMetadata]
    ) -> dict[NativePinNumber, NativeLibraryPinMetadata]:
        return dict(value)

    @property
    def pin_numbers(self) -> tuple[NativePinNumber, ...]:
        return tuple(sorted(self.pins_by_number))


class ComponentContract(StrictModel):
    value: NonEmptyText
    footprint: str
    part_id: Identifier | None = None


class NetlistContract(StrictModel):
    components: Mapping[Identifier, ComponentContract]
    nets: Mapping[NetName, tuple[Reference, ...]]
    unconnected_nets: Mapping[NetName, tuple[Reference, ...]] = Field(default_factory=dict)
    dnp_components: tuple[Identifier, ...] = ()
    component_symbols: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    pin_functions: Mapping[Reference, NonEmptyText] = Field(default_factory=dict)
    pin_electrical_types: Mapping[Reference, NonEmptyText] = Field(default_factory=dict)
    component_pin_numbers: Mapping[Identifier, tuple[NonEmptyText, ...]] = Field(
        default_factory=dict
    )

    @model_validator(mode="before")
    @classmethod
    def separate_native_unconnected_nets(
        cls, value: NetlistRawValue, info: ValidationInfo
    ) -> NetlistRawValue:
        return normalize_native_unconnected_nets(value, info)

    @model_validator(mode="after")
    def freeze_observed_mappings(self) -> Self:
        object.__setattr__(self, "components", MappingProxyType(dict(self.components)))
        object.__setattr__(self, "nets", MappingProxyType(dict(self.nets)))
        object.__setattr__(
            self,
            "unconnected_nets",
            MappingProxyType(dict(self.unconnected_nets)),
        )
        object.__setattr__(
            self,
            "component_symbols",
            MappingProxyType(dict(self.component_symbols)),
        )
        object.__setattr__(self, "pin_functions", MappingProxyType(dict(self.pin_functions)))
        object.__setattr__(
            self,
            "pin_electrical_types",
            MappingProxyType(dict(self.pin_electrical_types)),
        )
        object.__setattr__(
            self,
            "component_pin_numbers",
            MappingProxyType(dict(self.component_pin_numbers)),
        )
        return self

    @field_serializer(
        "components",
        "nets",
        "unconnected_nets",
        "component_symbols",
        "pin_functions",
        "pin_electrical_types",
        "component_pin_numbers",
        mode="plain",
    )
    def serialize_observed_mapping(
        self,
        value: Mapping[str, ComponentContract | tuple[str, ...] | str],
    ) -> dict[str, ComponentContract | tuple[str, ...] | str]:
        return dict(value)
