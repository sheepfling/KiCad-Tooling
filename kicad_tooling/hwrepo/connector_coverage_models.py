"""Typed connector inventory and pin-mapping coverage records."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, TypeAlias

from pydantic import Field, model_validator

from .connector_peer_pin_models import ConnectorPinRole
from .connector_power_peer_policy import validate_connector_pin_map, validate_power_peer_options
from .connector_reviewed_pin_metadata import validate_reviewed_pin_metadata
from .control_input_models import ControlElectricalType
from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    RepositoryPath,
    StrictModel,
)


class ConnectorMappedPinEvidence(StrictModel):
    interface_pin_number: NonEmptyText
    interface_signal: NonEmptyText
    component_pin: Reference
    role: ConnectorPinRole | None = None
    voltage_domain: NonEmptyText | None = None
    symbol_function: NonEmptyText | None = None
    electrical_type: NonEmptyText | None = None
    unconnected_reason: NonEmptyText | None = None
    nets: tuple[NetName, ...] = ()


ConnectorMappedPinEvidenceByComponentPin: TypeAlias = Mapping[Reference, ConnectorMappedPinEvidence]


class ConnectorUnreviewedPinEvidence(StrictModel):
    """Native symbol and assignment evidence for a pin absent from project review."""

    component_pin: Reference
    symbol_function: NonEmptyText | None = None
    electrical_type: NonEmptyText | None = None
    nets: tuple[NetName, ...] = ()


class ConnectorInterfaceReview(StrictModel):
    """Project-owned pinout and intentional-open decisions for one connector."""

    reference: Identifier
    disposition: Literal["interface", "not_applicable"]
    basis: NonEmptyText
    interface_id: Identifier | None = None
    pin_map: Mapping[NonEmptyText, NonEmptyText] = Field(default_factory=dict)
    unlisted_pin_reasons: Mapping[NonEmptyText, NonEmptyText] = Field(default_factory=dict)
    unconnected_pin_reasons: Mapping[NonEmptyText, NonEmptyText] = Field(default_factory=dict)
    expected_symbol: NonEmptyText | None = None
    expected_footprint: NonEmptyText | None = None
    expected_part_id: Identifier | None = None
    expected_pin_functions: Mapping[NonEmptyText, NonEmptyText] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    expected_pin_electrical_types: Mapping[NonEmptyText, ControlElectricalType] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    require_mapped_roles: bool = Field(default=False, exclude_if=lambda value: not value)
    require_connected_mapped_contacts: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    require_connected_power_roles: bool = Field(default=False, exclude_if=lambda value: not value)
    require_external_power_peer: bool = Field(default=False, exclude_if=lambda value: not value)
    require_named_power_peer_roles: bool = Field(default=False, exclude_if=lambda value: not value)
    require_separate_power_roles: bool = Field(default=False, exclude_if=lambda value: not value)
    require_common_supply: bool = Field(default=False, exclude_if=lambda value: not value)
    require_common_return: bool = Field(default=False, exclude_if=lambda value: not value)
    require_common_power_domains: bool = Field(default=False, exclude_if=lambda value: not value)
    require_separate_power_domains: bool = Field(default=False, exclude_if=lambda value: not value)
    require_group_common_power_domains: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    require_group_separate_power_roles: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    power_domain_comparison_group: Identifier | None = None
    power_domain_comparison_basis: NonEmptyText | None = None
    power_domain_group_members: tuple[Identifier, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    required_power_peer_components: Mapping[NonEmptyText, tuple[Identifier, ...]] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    require_all_power_peer_pins: bool = Field(default=False, exclude_if=lambda value: not value)
    required_power_peer_pins: Mapping[NonEmptyText, tuple[Reference, ...]] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: NonEmptyText | None = None
    return_comparison_group: Identifier | None = None
    return_comparison_basis: NonEmptyText | None = None
    supply_comparison_group: Identifier | None = None
    supply_comparison_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def complete_disposition(self) -> ConnectorInterfaceReview:
        validate_connector_pin_map(self.pin_map)
        validate_reviewed_pin_metadata(
            self.pin_map,
            self.expected_pin_functions,
            self.expected_pin_electrical_types,
            require_connected=self.require_connected_mapped_contacts,
            open_pins=self.unconnected_pin_reasons,
        )
        if (self.power_domain_comparison_group is None) != (
            self.power_domain_comparison_basis is None
        ):
            raise ValueError("Power domain comparison requires a group and review basis")
        if self.power_domain_comparison_group and not (
            self.require_separate_power_domains
            or self.require_group_common_power_domains
            or self.require_group_separate_power_roles
        ):
            raise ValueError("Power domain comparison requires a group policy")
        if (
            self.require_group_common_power_domains or self.require_group_separate_power_roles
        ) and not self.power_domain_comparison_group:
            raise ValueError("Group power checks require a comparison group")
        if self.power_domain_group_members:
            members = {ref.casefold() for ref in self.power_domain_group_members}
            if (
                not self.power_domain_comparison_group
                or len(members) != len(self.power_domain_group_members)
                or len(members) < 2
                or self.reference.casefold() not in members
            ):
                raise ValueError(
                    "Power group members require a group and distinct references including self"
                )
        validate_power_peer_options(
            self.reference,
            self.pin_map,
            self.required_power_peer_components,
            self.required_power_peer_pins,
            enabled=self.require_external_power_peer,
            all_pins=self.require_all_power_peer_pins,
            require_named=self.require_named_power_peer_roles,
        )
        if self.disposition == "interface":
            if self.interface_id is None or not self.pin_map:
                raise ValueError("Interface review needs an interface ID and a pin map")
            targets = tuple(self.pin_map.values())
            if len(set(targets)) != len(targets):
                raise ValueError("Interface pin map must use each component pin at most once")
            if set(targets) & set(self.unlisted_pin_reasons):
                raise ValueError("A component pin cannot be mapped and listed as unlisted")
            if not set(self.unconnected_pin_reasons) <= set(targets):
                raise ValueError("Unconnected-pin reasons must name mapped component pins")
        elif (
            self.interface_id is not None
            or self.expected_symbol
            or self.expected_footprint
            or self.expected_part_id
            or self.expected_pin_functions
            or self.expected_pin_electrical_types
            or self.pin_map
            or self.unlisted_pin_reasons
            or self.unconnected_pin_reasons
            or self.require_mapped_roles
            or self.require_connected_mapped_contacts
            or self.require_connected_power_roles
            or self.require_external_power_peer
            or self.require_named_power_peer_roles
            or self.require_separate_power_roles
            or self.require_common_supply
            or self.require_common_return
            or self.require_common_power_domains
            or self.require_separate_power_domains
            or self.require_group_common_power_domains
            or self.require_group_separate_power_roles
            or self.power_domain_comparison_group
            or self.power_domain_comparison_basis
            or self.power_domain_group_members
            or self.required_power_peer_components
            or self.required_power_peer_pins
            or self.require_all_power_peer_pins
            or self.peer_assignment_group is not None
            or self.peer_assignment_basis is not None
            or self.return_comparison_group is not None
            or self.return_comparison_basis is not None
            or self.supply_comparison_group is not None
            or self.supply_comparison_basis is not None
        ):
            raise ValueError(
                "Not-applicable review cannot contain interface or comparison-scope data"
            )
        if (self.peer_assignment_group is None) != (self.peer_assignment_basis is None):
            raise ValueError("Connector peer-assignment groups need a review basis")
        if (self.return_comparison_group is None) != (self.return_comparison_basis is None):
            raise ValueError("Connector return-comparison groups need a review basis")
        if (self.supply_comparison_group is None) != (self.supply_comparison_basis is None):
            raise ValueError("Connector supply-comparison groups need a review basis")
        return self


class ConnectorInventoryReview(StrictModel):
    """Project-owned basis for a complete connector-reference inventory review."""

    basis: NonEmptyText
    require_complete_native_symbols: bool = False


class ConnectorReviewsDocument(StrictModel):
    """Versioned connector review document used by source-bound fixture lanes."""

    schema_version: Literal["1"]
    connector_reviews: tuple[ConnectorInterfaceReview, ...]
    inventory_review: ConnectorInventoryReview


class ConnectorCoverageEntry(StrictModel):
    reference: Identifier
    status: Literal["COVERED", "NOT_APPLICABLE", "UNDECLARED", "INCOMPLETE", "STALE"]
    native_symbol: NonEmptyText | None = None
    native_footprint: NonEmptyText | None = None
    native_part_id: Identifier | None = None
    expected_symbol: NonEmptyText | None = None
    expected_footprint: NonEmptyText | None = None
    expected_part_id: Identifier | None = None
    expected_pin_functions: Mapping[NonEmptyText, NonEmptyText] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    expected_pin_electrical_types: Mapping[NonEmptyText, ControlElectricalType] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    interface_id: Identifier | None = None
    basis: NonEmptyText | None = None
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: NonEmptyText | None = None
    return_comparison_group: Identifier | None = None
    return_comparison_basis: NonEmptyText | None = None
    supply_comparison_group: Identifier | None = None
    supply_comparison_basis: NonEmptyText | None = None
    require_connected_mapped_contacts: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    require_connected_power_roles: bool = Field(default=False, exclude_if=lambda value: not value)
    require_external_power_peer: bool = Field(default=False, exclude_if=lambda value: not value)
    require_named_power_peer_roles: bool = Field(default=False, exclude_if=lambda value: not value)
    require_separate_power_roles: bool = Field(default=False, exclude_if=lambda value: not value)
    require_common_supply: bool = Field(default=False, exclude_if=lambda value: not value)
    require_common_return: bool = Field(default=False, exclude_if=lambda value: not value)
    require_common_power_domains: bool = Field(default=False, exclude_if=lambda value: not value)
    require_separate_power_domains: bool = Field(default=False, exclude_if=lambda value: not value)
    require_group_common_power_domains: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    require_group_separate_power_roles: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    power_domain_comparison_group: Identifier | None = None
    power_domain_comparison_basis: NonEmptyText | None = None
    power_domain_group_members: tuple[Identifier, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    required_power_peer_components: Mapping[NonEmptyText, tuple[Identifier, ...]] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    require_all_power_peer_pins: bool = Field(default=False, exclude_if=lambda value: not value)
    required_power_peer_pins: Mapping[NonEmptyText, tuple[Reference, ...]] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    interface_pin_map: Mapping[NonEmptyText, NonEmptyText] = Field(default_factory=dict)
    unlisted_pin_reasons: Mapping[NonEmptyText, NonEmptyText] = Field(default_factory=dict)
    mapped_pins: tuple[ConnectorMappedPinEvidence, ...] = ()
    unreviewed_component_pin_evidence: tuple[ConnectorUnreviewedPinEvidence, ...] = ()
    interface_pins_unmapped: tuple[NonEmptyText, ...] = ()
    interface_pins_unknown: tuple[NonEmptyText, ...] = ()
    component_pins_unaccounted: tuple[NonEmptyText, ...] = ()
    component_pins_unknown: tuple[NonEmptyText, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def complete_comparison_groups(self) -> ConnectorCoverageEntry:
        validate_reviewed_pin_metadata(
            self.interface_pin_map,
            self.expected_pin_functions,
            self.expected_pin_electrical_types,
            require_connected=self.require_connected_mapped_contacts,
            open_pins={
                pin.component_pin.rpartition(".")[2]: pin.unconnected_reason
                for pin in self.mapped_pins
                if pin.unconnected_reason is not None
            },
        )
        if self.status == "COVERED":
            by_number = {pin.component_pin.rpartition(".")[2]: pin for pin in self.mapped_pins}
            for number, expected in self.expected_pin_functions.items():
                if number not in by_number or by_number[number].symbol_function != expected:
                    raise ValueError("Covered connector pin function must match reviewed metadata")
            for number, expected in self.expected_pin_electrical_types.items():
                actual = by_number[number].electrical_type if number in by_number else None
                if actual is None or actual.casefold() != expected.casefold():
                    raise ValueError("Covered connector pin type must match reviewed metadata")
        if (
            self.status == "COVERED"
            and self.expected_symbol is not None
            and self.native_symbol != self.expected_symbol
        ):
            raise ValueError("Covered connector symbol must match the reviewed identity")
        if self.status == "COVERED":
            for label, expected, actual in (
                ("footprint", self.expected_footprint, self.native_footprint),
                ("PART_ID", self.expected_part_id, self.native_part_id),
            ):
                if expected is not None and actual != expected:
                    raise ValueError(f"Covered connector {label} must match the reviewed identity")
        if (self.power_domain_comparison_group is None) != (
            self.power_domain_comparison_basis is None
        ):
            raise ValueError("Power domain comparison requires a group and review basis")
        if self.power_domain_comparison_group and not (
            self.require_separate_power_domains
            or self.require_group_common_power_domains
            or self.require_group_separate_power_roles
        ):
            raise ValueError("Power domain comparison requires a group policy")
        if (
            self.require_group_common_power_domains or self.require_group_separate_power_roles
        ) and not self.power_domain_comparison_group:
            raise ValueError("Group power checks require a comparison group")
        if self.power_domain_group_members:
            members = {ref.casefold() for ref in self.power_domain_group_members}
            if (
                not self.power_domain_comparison_group
                or len(members) != len(self.power_domain_group_members)
                or len(members) < 2
                or self.reference.casefold() not in members
            ):
                raise ValueError(
                    "Power group members require a group and distinct references including self"
                )
        validate_connector_pin_map(self.interface_pin_map)
        validate_power_peer_options(
            self.reference,
            self.interface_pin_map,
            self.required_power_peer_components,
            self.required_power_peer_pins,
            enabled=self.require_external_power_peer,
            all_pins=self.require_all_power_peer_pins,
            require_named=self.require_named_power_peer_roles,
        )
        if self.status == "NOT_APPLICABLE" and (
            self.expected_symbol
            or self.expected_footprint
            or self.expected_part_id
            or self.expected_pin_functions
            or self.expected_pin_electrical_types
            or self.require_connected_mapped_contacts
            or self.require_connected_power_roles
            or self.require_external_power_peer
            or self.require_named_power_peer_roles
            or self.require_separate_power_roles
            or self.require_common_supply
            or self.require_common_return
            or self.require_common_power_domains
            or self.require_separate_power_domains
            or self.require_group_common_power_domains
            or self.require_group_separate_power_roles
            or self.power_domain_comparison_group
            or self.power_domain_comparison_basis
            or self.power_domain_group_members
        ):
            raise ValueError("Not-applicable connectors cannot require power checks")
        if (self.peer_assignment_group is None) != (self.peer_assignment_basis is None):
            raise ValueError("Connector peer-assignment groups need a review basis")
        if (self.return_comparison_group is None) != (self.return_comparison_basis is None):
            raise ValueError("Connector return-comparison groups need a review basis")
        if (self.supply_comparison_group is None) != (self.supply_comparison_basis is None):
            raise ValueError("Connector supply-comparison groups need a review basis")
        if self.status == "NOT_APPLICABLE" and any(
            group is not None
            for group in (
                self.peer_assignment_group,
                self.return_comparison_group,
                self.supply_comparison_group,
            )
        ):
            raise ValueError("Not-applicable connectors cannot join comparison groups")
        if self.unreviewed_component_pin_evidence:
            evidence_numbers = tuple(
                pin.component_pin.rsplit(".", 1)[-1]
                for pin in self.unreviewed_component_pin_evidence
            )
            if evidence_numbers != self.component_pins_unaccounted:
                raise ValueError(
                    "Unreviewed pin evidence must match the ordered unaccounted pin inventory"
                )
        return self


class ConnectorCoverageReport(StrictModel):
    """Coverage of explicitly identified or heuristically discovered connector candidates."""

    status: Literal["COMPLETE", "INCOMPLETE", "UNDECLARED", "UNASSESSED", "SCOPE_UNREVIEWED"]
    scope: NonEmptyText
    project_interfaces: tuple[Identifier, ...] = ()
    unbound_interface_ids: tuple[Identifier, ...] = ()
    inventory_review_basis: NonEmptyText | None = None
    require_complete_native_symbols: bool = False
    interface_catalog_path: RepositoryPath | None = None
    interface_catalog_sha256: Digest | None = None
    entries: tuple[ConnectorCoverageEntry, ...] = ()
    catalog_issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def inventory_review_matches_status(self) -> ConnectorCoverageReport:
        if self.status == "COMPLETE" and self.inventory_review_basis is None:
            raise ValueError("Complete connector coverage requires an inventory review basis")
        if self.status in {"UNASSESSED", "SCOPE_UNREVIEWED"} and (
            self.inventory_review_basis is not None
        ):
            raise ValueError(f"{self.status} connector coverage cannot include an inventory basis")
        return self
