"""Typed project requirements for source-bound PCB return-path checks."""

from __future__ import annotations

from itertools import chain
from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel
from .pcb_return_footprint_consistency import validate_return_footprints
from .pcb_return_identity_consistency import validate_return_identity_consistency
from .pcb_return_identity_models import PcbReturnSchematicIdentity
from .pcb_return_via_models import PcbReturnViaLimits


class PcbReturnEndpointRequirement(StrictModel):
    """One exact PCB pad with an optional explicit schematic-pin mapping."""

    pad: Reference
    net: NetName
    footprint: NonEmptyText
    schematic_pin: Reference | None = None
    schematic_identity: PcbReturnSchematicIdentity | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def exact_pad_reference(self) -> PcbReturnEndpointRequirement:
        if self.schematic_identity is not None and self.schematic_pin is None:
            raise ValueError("Schematic identity requires an explicit schematic pin mapping")
        if self.pad.count(".") != 1:
            raise ValueError("PCB return endpoints must use an exact reference.pad number")
        if self.schematic_pin is not None:
            if self.schematic_pin.count(".") != 1:
                raise ValueError("PCB return schematic mappings must use an exact reference.pin")
            pad_reference, _ = self.pad.split(".", maxsplit=1)
            pin_reference, _ = self.schematic_pin.split(".", maxsplit=1)
            if pad_reference.casefold() != pin_reference.casefold():
                raise ValueError(
                    "PCB return schematic pins must belong to the endpoint's footprint reference"
                )
        if PurePosixPath(self.net).is_absolute():
            raise ValueError("Use the native net name without a leading slash")
        return self


class PcbReturnBondRequirement(StrictModel):
    """One reviewed, fitted KiCad net-tie footprint and its exact bridge groups."""

    reference: Identifier
    footprint: NonEmptyText
    pad_groups: Annotated[tuple[tuple[Reference, ...], ...], Field(min_length=1)]
    schematic_nets: dict[Reference, NetName] = Field(default_factory=dict)
    schematic_identity: PcbReturnSchematicIdentity | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    require_direct_pad_contact: bool = False

    @model_validator(mode="after")
    def exact_bridge_groups(self) -> PcbReturnBondRequirement:
        if self.schematic_identity is not None:
            if not self.schematic_nets:
                raise ValueError("Bond schematic identity requires explicit schematic nets")
            if (
                self.schematic_identity.pin_function is not None
                or self.schematic_identity.pin_electrical_type is not None
            ):
                raise ValueError("Bond schematic identity cannot specify endpoint pin metadata")
        if not self.pad_groups or any(len(group) < 2 for group in self.pad_groups):
            raise ValueError("Each declared PCB return bond group needs at least two exact pads")
        pads = [pad for group in self.pad_groups for pad in group]
        if any(pad.count(".") != 1 for pad in pads):
            raise ValueError("PCB return bond groups must use exact reference.pad numbers")
        if len({pad.casefold() for pad in pads}) != len(pads):
            raise ValueError("PCB return bond pads must occur in exactly one declared group")
        prefix = f"{self.reference}.".casefold()
        if any(not pad.casefold().startswith(prefix) for pad in pads):
            raise ValueError("PCB return bond pads must belong to the declared component")
        if self.schematic_nets and (
            len({pin.casefold() for pin in self.schematic_nets}) != len(self.schematic_nets)
            or {pin.casefold() for pin in self.schematic_nets} != {pad.casefold() for pad in pads}
        ):
            raise ValueError("PCB return bond schematic nets must cover exactly its bridge pads")
        if any(PurePosixPath(net).is_absolute() for net in self.schematic_nets.values()):
            raise ValueError("Use native bond net names without a leading slash")
        if self.schematic_nets:
            nets = {pin.casefold(): net for pin, net in self.schematic_nets.items()}
            if any(len({nets[pad.casefold()] for pad in group}) < 2 for group in self.pad_groups):
                raise ValueError("Each mapped PCB return bond group must bridge distinct nets")
        return self


class PcbReturnDomainRequirement(StrictModel):
    """A required physical return domain; separate domains declare isolation."""

    id: Identifier
    basis: NonEmptyText
    topology: Literal["direct", "bonded"]
    endpoints: Annotated[tuple[PcbReturnEndpointRequirement, ...], Field(min_length=2)]
    bonds: tuple[PcbReturnBondRequirement, ...] = ()
    via_limits: PcbReturnViaLimits | None = None

    @model_validator(mode="after")
    def valid_return_topology(self) -> PcbReturnDomainRequirement:
        pads = [item.pad.casefold() for item in self.endpoints]
        if self.via_limits is not None:
            for overrides in (
                self.via_limits.endpoint_via_count_overrides,
                self.via_limits.endpoint_distance_overrides_nm,
            ):
                if not {pad.casefold() for pad in overrides} <= set(pads):
                    raise ValueError("Endpoint via overrides must name reviewed domain pads")
        if len(set(pads)) != len(pads):
            raise ValueError("PCB return domain endpoints must be unique")
        schematic_mappings = [item.schematic_pin is not None for item in self.endpoints]
        if any(schematic_mappings) and not all(schematic_mappings):
            raise ValueError(
                "PCB return domain schematic-pin mappings must cover all endpoints or none"
            )
        if len({item.reference.casefold() for item in self.bonds}) != len(self.bonds):
            raise ValueError("PCB return bond component references must be unique")
        bond_pads = {
            pad.casefold() for bond in self.bonds for group in bond.pad_groups for pad in group
        }
        if bond_pads & set(pads):
            raise ValueError("PCB return endpoints cannot also be bond pads")
        if self.topology == "direct":
            if self.bonds:
                raise ValueError("Direct PCB return domains cannot declare net-tie bonds")
            if len({item.net.casefold() for item in self.endpoints}) != 1:
                raise ValueError("Direct PCB return endpoints must declare one common net")
        else:
            if not self.bonds:
                raise ValueError("Bonded PCB return domains must declare exact net-tie groups")
            if len({item.net.casefold() for item in self.endpoints}) < 2:
                raise ValueError(
                    "Bonded PCB return domains must declare at least two distinct nets"
                )
        return self


class PcbReturnPathsAnalysis(StrictModel):
    """Source-bound PCB copper connectivity requirements for reviewed returns."""

    mode: Literal["required"] = "required"
    basis: NonEmptyText
    domains: Annotated[tuple[PcbReturnDomainRequirement, ...], Field(min_length=1)]
    require_declared_bonds: bool = False

    @model_validator(mode="after")
    def unique_domains_and_endpoints(self) -> PcbReturnPathsAnalysis:
        validate_return_footprints(
            chain(
                (
                    (endpoint.pad.split(".", 1)[0], endpoint.footprint)
                    for domain in self.domains
                    for endpoint in domain.endpoints
                ),
                (
                    (bond.reference, bond.footprint)
                    for domain in self.domains
                    for bond in domain.bonds
                ),
            )
        )
        validate_return_identity_consistency(
            chain(
                (
                    (endpoint.schematic_pin, endpoint.schematic_identity)
                    for domain in self.domains
                    for endpoint in domain.endpoints
                    if endpoint.schematic_pin is not None
                    and endpoint.schematic_identity is not None
                ),
                (
                    (bond.reference, bond.schematic_identity)
                    for domain in self.domains
                    for bond in domain.bonds
                    if bond.schematic_identity is not None
                ),
            )
        )
        if len({domain.id.casefold() for domain in self.domains}) != len(self.domains):
            raise ValueError("PCB return domain IDs must be unique")
        pads = [item.pad.casefold() for domain in self.domains for item in domain.endpoints]
        bonds = [bond.reference.casefold() for domain in self.domains for bond in domain.bonds]
        mapped_pins = [
            item.schematic_pin.casefold()
            for domain in self.domains
            for item in domain.endpoints
            if item.schematic_pin is not None
        ]
        if len(set(mapped_pins)) != len(mapped_pins):
            raise ValueError("PCB return schematic pins must map to only one endpoint")
        if len(set(pads)) != len(pads):
            raise ValueError("PCB return endpoint pads must belong to one domain only")
        if len(set(bonds)) != len(bonds):
            raise ValueError("PCB return bond components must belong to one domain only")
        return self
