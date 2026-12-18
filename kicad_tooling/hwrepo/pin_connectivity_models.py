"""Typed contracts for exact project-authored relationships between schematic pins."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .control_input_models import ControlElectricalType
from .model_primitives import (
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    PositiveCount,
    Reference,
    StrictModel,
)
from .pin_allowed_peers import validate_allowed_peers
from .pin_exact_net_members import validate_exact_net_members
from .pin_metadata_contracts import validate_pin_metadata_contracts
from .pin_relationship_closure import validate_pin_relationship_closure
from .pin_review_inventory import validate_reviewed_pin_inventories


class PinRelationshipRule(StrictModel):
    id: Identifier
    basis: NonEmptyText
    topology: Literal["common_net", "separate_nets", "assigned", "unconnected"]
    pins: Annotated[tuple[Reference, ...], Field(min_length=1)]
    require_complete_symbol_inventory: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    require_fitted_components: bool = Field(default=False, exclude_if=lambda value: not value)
    require_complete_peer_inventories: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    net: NetName | None = None
    forbidden_nets: tuple[NetName, ...] = Field(default=(), exclude_if=lambda v: not v)
    allowed_nets: tuple[NetName, ...] = Field(default=(), exclude_if=lambda v: not v)
    peer_references: tuple[Identifier, ...] = Field(default=(), exclude_if=lambda v: not v)
    peer_pins: tuple[Reference, ...] = Field(default=(), exclude_if=lambda v: not v)
    required_peer_pins: tuple[Reference, ...] = Field(default=(), exclude_if=lambda v: not v)
    forbidden_peer_pins: tuple[Reference, ...] = Field(default=(), exclude_if=lambda v: not v)
    allowed_peer_pins: tuple[Reference, ...] = Field(default=(), exclude_if=lambda v: not v)
    exact_net_members: tuple[Reference, ...] = Field(default=(), exclude_if=lambda v: not v)
    expected_pin_functions: dict[Reference, NonEmptyText] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    expected_pin_electrical_types: dict[Reference, ControlElectricalType] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    expected_component_symbols: dict[Identifier, NonEmptyText] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    expected_component_footprints: dict[Identifier, NonEmptyText] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    expected_component_part_ids: dict[Identifier, Identifier] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    minimum_peer_components: PositiveCount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    minimum_external_pins: PositiveCount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    minimum_distinct_nets: PositiveCount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    maximum_distinct_nets: PositiveCount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    maximum_external_references: NonNegativeCount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    maximum_external_pins: NonNegativeCount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def valid_relationship(self) -> PinRelationshipRule:
        if self.require_complete_peer_inventories and not (
            self.minimum_peer_components is not None
            or self.minimum_external_pins is not None
            or self.maximum_external_pins is not None
            or self.maximum_external_references is not None
            or self.allowed_peer_pins
            or self.required_peer_pins
        ):
            raise ValueError("Complete peer inventories require a peer or fanout constraint")
        validate_allowed_peers(self)
        validate_exact_net_members(self)
        if self.minimum_distinct_nets is not None or self.maximum_distinct_nets is not None:
            if self.topology != "assigned":
                raise ValueError("Net cardinality bounds require an assigned relationship")
            if self.minimum_distinct_nets is not None and self.minimum_distinct_nets > len(
                self.pins
            ):
                raise ValueError("Distinct net minimum exceeds the number of pins")
            if self.maximum_distinct_nets is not None and self.maximum_distinct_nets > len(
                self.pins
            ):
                raise ValueError("Distinct net maximum exceeds the number of pins")
            if (
                self.minimum_distinct_nets is not None
                and self.maximum_distinct_nets is not None
                and self.minimum_distinct_nets > self.maximum_distinct_nets
            ):
                raise ValueError("Distinct net minimum exceeds the maximum")
        if any(pin.count(".") != 1 for pin in self.pins):
            raise ValueError("Pin relationships must use exact reference.pin identifiers")
        if len({pin.casefold() for pin in self.pins}) != len(self.pins):
            raise ValueError("Pin relationship pins must be unique")
        for metadata in (self.expected_pin_functions, self.expected_pin_electrical_types):
            metadata_pins = [pin.casefold() for pin in metadata]
            if len(set(metadata_pins)) != len(metadata_pins) or not set(metadata_pins) <= {
                pin.casefold() for pin in self.pins
            }:
                raise ValueError("Expected pin metadata must uniquely identify pins in the rule")
        for identities in (
            self.expected_component_symbols,
            self.expected_component_footprints,
            self.expected_component_part_ids,
        ):
            refs = [ref.casefold() for ref in identities]
            if len(refs) != len(set(refs)) or not set(refs) <= {
                pin.rpartition(".")[0].casefold() for pin in self.pins
            }:
                raise ValueError(
                    "Expected identities must uniquely identify components in the rule"
                )
        if self.topology in {"common_net", "separate_nets"} and len(self.pins) < 2:
            raise ValueError("Connected pin relationships need at least two pins")
        if self.topology != "common_net" and self.net is not None:
            raise ValueError("Only common-net relationships can name one net")
        if self.maximum_external_references is not None or self.maximum_external_pins is not None:
            if self.topology not in {"assigned", "common_net"}:
                raise ValueError("External fanout ceilings require assigned or common-net rules")
            if self.minimum_peer_components is not None and (
                (
                    self.maximum_external_references is not None
                    and self.minimum_peer_components > self.maximum_external_references
                )
                or (
                    self.maximum_external_pins is not None
                    and self.minimum_peer_components > self.maximum_external_pins
                )
            ):
                raise ValueError("External fanout ceiling is below the fitted peer minimum")
        if self.minimum_external_pins is not None:
            if self.topology not in {"assigned", "common_net"}:
                raise ValueError("External pin minima require assigned or common-net rules")
            if (
                self.maximum_external_pins is not None
                and self.minimum_external_pins > self.maximum_external_pins
            ):
                raise ValueError("External pin minimum exceeds the ceiling")
            if self.allowed_peer_pins and self.minimum_external_pins > len(self.allowed_peer_pins):
                raise ValueError("External pin minimum exceeds the allowed peer inventory")
        if self.forbidden_peer_pins:
            if self.topology not in {"assigned", "common_net"}:
                raise ValueError(
                    "Forbidden peer pins require an assigned or common-net relationship"
                )
            if any(pin.count(".") != 1 for pin in self.forbidden_peer_pins) or len(
                {pin.casefold() for pin in self.forbidden_peer_pins}
            ) != len(self.forbidden_peer_pins):
                raise ValueError(
                    "Forbidden peer pins must be unique exact reference.pin identifiers"
                )
            if {pin.casefold() for pin in self.pins} & {
                pin.casefold() for pin in self.forbidden_peer_pins
            }:
                raise ValueError("A relationship cannot forbid its own pins")
            if {pin.casefold() for pin in self.required_peer_pins} & {
                pin.casefold() for pin in self.forbidden_peer_pins
            }:
                raise ValueError("Required and forbidden peer pins must be disjoint")
        if self.required_peer_pins:
            if self.topology != "common_net":
                raise ValueError("Required peer pins need a common-net relationship")
            if self.peer_pins or self.peer_references:
                raise ValueError("Required peer pins cannot be combined with peer filters")
            if any(pin.count(".") != 1 for pin in self.required_peer_pins) or len(
                {pin.casefold() for pin in self.required_peer_pins}
            ) != len(self.required_peer_pins):
                raise ValueError(
                    "Required peer pins must be unique exact reference.pin identifiers"
                )
            own = {pin.rpartition(".")[0].casefold() for pin in self.pins}
            if any(pin.rpartition(".")[0].casefold() in own for pin in self.required_peer_pins):
                raise ValueError("Required peer pins must be outside the rule components")
        if self.peer_pins:
            if self.peer_references:
                raise ValueError("Peer pins and peer references are mutually exclusive")
            if self.minimum_peer_components is None:
                raise ValueError("Peer pins require a positive peer-component minimum")
            if any(pin.count(".") != 1 for pin in self.peer_pins) or len(
                {pin.casefold() for pin in self.peer_pins}
            ) != len(self.peer_pins):
                raise ValueError("Peer pins must be unique exact reference.pin identifiers")
            peer_components = {pin.rpartition(".")[0].casefold() for pin in self.peer_pins}
            own = {pin.rpartition(".")[0].casefold() for pin in self.pins}
            if own & peer_components:
                raise ValueError("Peer pins must be outside the rule components")
            if self.minimum_peer_components > len(peer_components):
                raise ValueError("Peer minimum exceeds the reviewed peer component inventory")
        if self.peer_references:
            if self.minimum_peer_components is None:
                raise ValueError("Peer references require a positive peer-component minimum")
            if len({ref.casefold() for ref in self.peer_references}) != len(self.peer_references):
                raise ValueError("Peer references must be unique")
            own = {pin.rpartition(".")[0].casefold() for pin in self.pins}
            if own & {ref.casefold() for ref in self.peer_references}:
                raise ValueError("Peer references must be outside the rule components")
            if self.minimum_peer_components > len(self.peer_references):
                raise ValueError("Peer minimum exceeds the reviewed peer inventory")
        if self.minimum_peer_components is not None and self.topology not in {
            "assigned",
            "common_net",
        }:
            raise ValueError(
                "Only assigned or common-net relationships can require peer components"
            )
        if self.allowed_nets and self.topology not in {"assigned", "common_net"}:
            raise ValueError(
                "Only assigned or common-net relationships can restrict allowed net names"
            )
        if len(set(self.allowed_nets)) != len(self.allowed_nets) or any(
            PurePosixPath(net).is_absolute() for net in self.allowed_nets
        ):
            raise ValueError("Allowed nets must be unique native net names without a leading slash")
        if set(self.allowed_nets) & set(self.forbidden_nets):
            raise ValueError("Allowed and forbidden nets must be disjoint")
        if self.forbidden_nets and self.topology not in {"assigned", "common_net"}:
            raise ValueError("Only assigned or common-net relationships can exclude net names")
        if len(set(self.forbidden_nets)) != len(self.forbidden_nets) or any(
            PurePosixPath(net).is_absolute() for net in self.forbidden_nets
        ):
            raise ValueError(
                "Forbidden nets must be unique native net names without a leading slash"
            )
        if self.net is not None and PurePosixPath(self.net).is_absolute():
            raise ValueError("Use the native net name without a leading slash")
        return self


class PinConnectivityAnalysis(StrictModel):
    mode: Literal["required"] = "required"
    basis: NonEmptyText
    rules: Annotated[tuple[PinRelationshipRule, ...], Field(min_length=1)]
    reviewed_pin_inventories: dict[Identifier, tuple[Identifier, ...]] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )

    @model_validator(mode="after")
    def distinct_rules(self) -> PinConnectivityAnalysis:
        identifiers = [rule.id.casefold() for rule in self.rules]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Pin relationship IDs must be unique")
        for index, rule in enumerate(self.rules):
            for other in self.rules[index + 1 :]:
                conflict = _pin_relationship_conflict(rule, other)
                if conflict is not None:
                    raise ValueError(
                        f"Pin relationship rules {rule.id!r} and {other.id!r} conflict: {conflict}"
                    )
        validate_pin_relationship_closure(self.rules)
        validate_pin_metadata_contracts(self.rules)
        validate_reviewed_pin_inventories(self.reviewed_pin_inventories, self.rules)
        return self


def _pin_relationship_conflict(left: PinRelationshipRule, right: PinRelationshipRule) -> str | None:
    """Return a reason when two authored rules cannot both hold."""
    overlap = {pin.casefold() for pin in left.pins} & {pin.casefold() for pin in right.pins}
    if not overlap:
        return None

    if "unconnected" in {left.topology, right.topology}:
        if left.topology != right.topology:
            return "an unconnected requirement overlaps a requirement for assigned nets"
        return None

    if left.topology == right.topology == "common_net":
        if left.net is not None and right.net is not None and left.net != right.net:
            return "overlapping common-net requirements specify different net names"
        return None

    topologies = {left.topology, right.topology}
    if topologies == {"common_net", "separate_nets"} and len(overlap) > 1:
        return "overlapping pins are required to share and separate from one another"
    return None
