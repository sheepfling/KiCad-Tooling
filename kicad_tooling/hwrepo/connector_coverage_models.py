"""Typed connector inventory and pin-mapping coverage records."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal, TypeAlias

from pydantic import Field, field_serializer, field_validator, model_validator

from .connector_peer_pin_models import ConnectorPinRole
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
    unconnected_reason: NonEmptyText | None = None
    nets: tuple[NetName, ...] = ()


ConnectorMappedPinEvidenceByComponentPin: TypeAlias = Mapping[Reference, ConnectorMappedPinEvidence]
ConnectorReviewTextMap: TypeAlias = Mapping[NonEmptyText, NonEmptyText]


class ConnectorUnreviewedPinEvidence(StrictModel):
    """Native symbol and assignment evidence for a pin absent from project review."""

    component_pin: Reference
    symbol_function: NonEmptyText | None = None
    electrical_type: NonEmptyText | None = None
    nets: tuple[NetName, ...] = ()


class ConnectorFootprintCandidateEvidence(StrictModel):
    """Native footprint-library identity that brought a component into coverage."""

    library: NonEmptyText
    footprint: NonEmptyText


class ConnectorInterfaceReview(StrictModel):
    """Project-owned pinout and intentional-open decisions for one connector."""

    reference: Identifier
    disposition: Literal["interface", "not_applicable"]
    basis: NonEmptyText
    interface_id: Identifier | None = None
    pin_map: ConnectorReviewTextMap = Field(default_factory=dict)
    unlisted_pin_reasons: ConnectorReviewTextMap = Field(default_factory=dict)
    unconnected_pin_reasons: ConnectorReviewTextMap = Field(default_factory=dict)
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: NonEmptyText | None = None
    return_comparison_group: Identifier | None = None
    return_comparison_basis: NonEmptyText | None = None
    supply_comparison_group: Identifier | None = None
    supply_comparison_basis: NonEmptyText | None = None

    @field_validator("pin_map", "unlisted_pin_reasons", "unconnected_pin_reasons")
    @classmethod
    def freeze_review_maps(cls, value: ConnectorReviewTextMap) -> ConnectorReviewTextMap:
        """Copy and freeze project-authored pin decisions at model admission."""
        return MappingProxyType(dict(value))

    @field_serializer("pin_map", "unlisted_pin_reasons", "unconnected_pin_reasons", mode="plain")
    def serialize_review_maps(
        self, value: ConnectorReviewTextMap
    ) -> dict[NonEmptyText, NonEmptyText]:
        """Keep the version-1 contract's ordinary JSON-object fields."""
        return dict(value)

    @model_validator(mode="after")
    def complete_disposition(self) -> ConnectorInterfaceReview:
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
            or self.pin_map
            or self.unlisted_pin_reasons
            or self.unconnected_pin_reasons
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


class ConnectorReviewsDocument(StrictModel):
    """Versioned connector review document used by source-bound fixture lanes."""

    schema_version: Literal["1"]
    connector_reviews: tuple[ConnectorInterfaceReview, ...]
    inventory_review: ConnectorInventoryReview


class ConnectorCoverageEntry(StrictModel):
    reference: Identifier
    status: Literal["COVERED", "NOT_APPLICABLE", "UNDECLARED", "INCOMPLETE", "STALE"]
    interface_id: Identifier | None = None
    basis: NonEmptyText | None = None
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: NonEmptyText | None = None
    return_comparison_group: Identifier | None = None
    return_comparison_basis: NonEmptyText | None = None
    supply_comparison_group: Identifier | None = None
    supply_comparison_basis: NonEmptyText | None = None
    footprint_candidate_evidence: ConnectorFootprintCandidateEvidence | None = None
    interface_pin_map: ConnectorReviewTextMap = Field(default_factory=dict)
    unlisted_pin_reasons: ConnectorReviewTextMap = Field(default_factory=dict)
    mapped_pins: tuple[ConnectorMappedPinEvidence, ...] = ()
    unreviewed_component_pin_evidence: tuple[ConnectorUnreviewedPinEvidence, ...] = ()
    interface_pins_unmapped: tuple[NonEmptyText, ...] = ()
    interface_pins_unknown: tuple[NonEmptyText, ...] = ()
    component_pins_unaccounted: tuple[NonEmptyText, ...] = ()
    component_pins_unknown: tuple[NonEmptyText, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()

    @field_validator("interface_pin_map", "unlisted_pin_reasons")
    @classmethod
    def freeze_coverage_maps(cls, value: ConnectorReviewTextMap) -> ConnectorReviewTextMap:
        """Copy and freeze the authored map projection retained by coverage."""
        return MappingProxyType(dict(value))

    @field_serializer("interface_pin_map", "unlisted_pin_reasons", mode="plain")
    def serialize_coverage_maps(
        self, value: ConnectorReviewTextMap
    ) -> dict[NonEmptyText, NonEmptyText]:
        """Keep coverage report fields as ordinary dictionaries."""
        return dict(value)

    @model_validator(mode="after")
    def complete_comparison_groups(self) -> ConnectorCoverageEntry:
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

    status: Literal[
        "COMPLETE", "INCOMPLETE", "UNDECLARED", "UNASSESSED", "SCOPE_UNREVIEWED", "BLOCKED"
    ]
    scope: NonEmptyText
    netlist_sha256: Digest | None = None
    project_manifest_sha256: Digest | None = None
    project_interfaces: tuple[Identifier, ...] = ()
    unbound_interface_ids: tuple[Identifier, ...] = ()
    inventory_review_basis: NonEmptyText | None = None
    interface_catalog_path: RepositoryPath | None = None
    interface_catalog_sha256: Digest | None = None
    entries: tuple[ConnectorCoverageEntry, ...] = ()
    catalog_issues: tuple[NonEmptyText, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def inventory_review_matches_status(self) -> ConnectorCoverageReport:
        if self.status == "COMPLETE" and self.inventory_review_basis is None:
            raise ValueError("Complete connector coverage requires an inventory review basis")
        if self.status in {"UNASSESSED", "SCOPE_UNREVIEWED"} and (
            self.inventory_review_basis is not None
        ):
            raise ValueError(f"{self.status} connector coverage cannot include an inventory basis")
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked connector coverage must explain the evidence gap")
        if self.status == "BLOCKED" and self.entries:
            raise ValueError("Blocked connector coverage cannot retain source-derived entries")
        return self

    @property
    def uses_interface_catalog(self) -> bool:
        """Whether coverage depends on an authored project interface catalog."""
        return (
            self.interface_catalog_path is not None
            or self.interface_catalog_sha256 is not None
            or bool(self.project_interfaces)
            or any(
                entry.interface_id is not None or bool(entry.interface_pin_map)
                for entry in self.entries
            )
        )

    @property
    def reviewed_connector_references(self) -> tuple[str, ...]:
        """Return connector references with an explicitly reviewed interface identity."""
        return tuple(entry.reference for entry in self.entries if entry.interface_id is not None)
