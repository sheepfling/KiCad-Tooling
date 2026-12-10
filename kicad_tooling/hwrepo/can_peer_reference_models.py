"""Typed applicability coverage for CAN peer-reference review."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    Reference,
    StrictModel,
)


class CanPeerReferencePinAssignmentEvidence(StrictModel):
    """One retained native return-pin assignment for a CAN endpoint."""

    pin: Reference
    function: NonEmptyText
    electrical_type: NonEmptyText
    net: NetName


class CanPeerReferenceEndpointEvidence(StrictModel):
    """Exact native CAN line and reference assignments for one fitted endpoint."""

    reference: Identifier
    canh_pin: Reference
    canh_net: NetName
    canl_pin: Reference
    canl_net: NetName
    reference_net: NetName | None
    reference_pins: tuple[CanPeerReferencePinAssignmentEvidence, ...] = ()

    @model_validator(mode="after")
    def assignments_match_endpoint(self) -> CanPeerReferenceEndpointEvidence:
        reference_key = self.reference.casefold()
        if (
            self.canh_pin.rsplit(".", 1)[0].casefold() != reference_key
            or self.canl_pin.rsplit(".", 1)[0].casefold() != reference_key
            or self.canh_net.casefold() == self.canl_net.casefold()
        ):
            raise ValueError("CAN endpoint pins must match a distinct native line pair")
        if any(
            item.pin.rsplit(".", 1)[0].casefold() != reference_key for item in self.reference_pins
        ):
            raise ValueError("CAN reference pins must belong to their endpoint")
        pin_keys = tuple(item.pin.casefold() for item in self.reference_pins)
        if len(pin_keys) != len(set(pin_keys)):
            raise ValueError("CAN reference-pin assignments must be unique")
        reference_nets = {item.net.casefold() for item in self.reference_pins}
        if len(reference_nets) == 1:
            only_net = next(iter(reference_nets))
            if self.reference_net is None or self.reference_net.casefold() != only_net:
                raise ValueError("CAN reference net must match its retained pin assignments")
        elif self.reference_net is not None:
            raise ValueError("An incomplete CAN reference assignment cannot claim one net")
        return self


class CanPeerReferenceCandidateSource(StrictModel):
    """All retained native rows needed to rebuild one CAN peer-reference candidate."""

    canh_net: NetName
    canl_net: NetName
    endpoints: Annotated[tuple[CanPeerReferenceEndpointEvidence, ...], Field(min_length=2)]
    incomplete_references: tuple[Identifier, ...] = ()
    disposition: Literal["SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"]

    @model_validator(mode="after")
    def candidate_source_is_a_split_reference_bus(self) -> CanPeerReferenceCandidateSource:
        if self.canh_net.casefold() == self.canl_net.casefold():
            raise ValueError("CAN peer-reference candidate line nets must be distinct")
        endpoint_keys = tuple(item.reference.casefold() for item in self.endpoints)
        if len(endpoint_keys) != len(set(endpoint_keys)):
            raise ValueError("CAN peer-reference candidate endpoints must be unique")
        if any(
            item.canh_net.casefold() != self.canh_net.casefold()
            or item.canl_net.casefold() != self.canl_net.casefold()
            for item in self.endpoints
        ):
            raise ValueError("CAN peer-reference endpoints must share the retained line pair")
        expected_incomplete = tuple(
            item.reference for item in self.endpoints if item.reference_net is None
        )
        if tuple(item.casefold() for item in self.incomplete_references) != tuple(
            item.casefold() for item in expected_incomplete
        ):
            raise ValueError("CAN incomplete references must match endpoint assignments")
        reference_nets = {
            item.reference_net.casefold()
            for item in self.endpoints
            if item.reference_net is not None
        }
        if len(reference_nets) < 2:
            raise ValueError("CAN peer-reference candidates need at least two reference nets")
        if (self.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW") != bool(
            self.incomplete_references
        ):
            raise ValueError("CAN split-reference disposition must match incomplete endpoints")
        return self

    @property
    def participants(self) -> tuple[Identifier, ...]:
        """Return the retained endpoint references in scan order."""
        return tuple(item.reference for item in self.endpoints)

    @property
    def reference_nets(self) -> tuple[NetName, ...]:
        """Return the distinct retained reference domains in stable order."""
        return tuple(
            sorted(
                {item.reference_net for item in self.endpoints if item.reference_net is not None},
                key=lambda item: (item.casefold(), item),
            )
        )


class CanPeerReferenceBusCoverage(StrictModel):
    """Source-bound state for one shared native CANH/CANL pair."""

    canh_net: NetName
    canl_net: NetName
    participants: Annotated[tuple[Identifier, ...], Field(min_length=2)]
    reference_nets: tuple[NetName, ...] = ()
    incomplete_references: tuple[Identifier, ...] = ()
    disposition: Literal[
        "COMMON_REFERENCE",
        "INCOMPLETE",
        "SPLIT_REFERENCE_REVIEW",
        "PARTIAL_SPLIT_REFERENCE_REVIEW",
        "COMPONENT_PEER_REVIEW_COVERS",
    ]

    @model_validator(mode="after")
    def disposition_matches_evidence(self) -> CanPeerReferenceBusCoverage:
        if self.canh_net.casefold() == self.canl_net.casefold():
            raise ValueError("CAN peer-reference signal nets must be distinct")
        for values, label in (
            (self.participants, "participants"),
            (self.reference_nets, "reference nets"),
            (self.incomplete_references, "incomplete references"),
        ):
            if len({item.casefold() for item in values}) != len(values):
                raise ValueError(f"CAN peer-reference {label} must be unique")
        if not {item.casefold() for item in self.incomplete_references} <= {
            item.casefold() for item in self.participants
        }:
            raise ValueError("Incomplete CAN references must be bus participants")
        if self.disposition == "COMMON_REFERENCE" and (
            len(self.reference_nets) != 1 or self.incomplete_references
        ):
            raise ValueError("Common-reference CAN evidence must be complete and use one net")
        if self.disposition == "INCOMPLETE" and (
            not self.incomplete_references or len(self.reference_nets) > 1
        ):
            raise ValueError("Incomplete CAN evidence must name an endpoint without a known split")
        if self.disposition == "SPLIT_REFERENCE_REVIEW" and (
            len(self.reference_nets) < 2 or self.incomplete_references
        ):
            raise ValueError("CAN split-reference review needs two complete reference nets")
        if self.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW" and (
            len(self.reference_nets) < 2 or not self.incomplete_references
        ):
            raise ValueError("Partial CAN split review needs split and incomplete evidence")
        if self.disposition == "COMPONENT_PEER_REVIEW_COVERS" and (
            len(self.reference_nets) < 2 or self.incomplete_references
        ):
            raise ValueError("Covered CAN split evidence needs complete distinct reference nets")
        return self


class CanPeerReferenceCoverageReport(StrictModel):
    """Applicability counts for the source-bound CAN reference heuristic."""

    rule_id: Literal["bus.can_peer_reference_review"]
    status: Literal["NO_SHARED_CAN_BUSES", "INCOMPLETE", "EVALUATED"]
    mode: Literal["review", "block", "off"]
    netlist_sha256: Digest
    recognized_endpoint_count: NonNegativeCount = 0
    shared_can_bus_count: NonNegativeCount = 0
    common_reference_bus_count: NonNegativeCount = 0
    incomplete_reference_bus_count: NonNegativeCount = 0
    split_reference_bus_count: NonNegativeCount = 0
    candidate_group_count: NonNegativeCount = 0
    component_peer_covered_bus_count: NonNegativeCount = 0
    entries: tuple[CanPeerReferenceBusCoverage, ...] = ()
    # None preserves the prior count-only wire contract for report schemas 1-18.
    candidate_sources: tuple[CanPeerReferenceCandidateSource, ...] | None = None

    @model_validator(mode="after")
    def counts_match_evidence(self) -> CanPeerReferenceCoverageReport:
        if len(self.entries) != self.shared_can_bus_count:
            raise ValueError("CAN peer-reference entries must cover every shared line pair")
        bus_keys = {(item.canh_net.casefold(), item.canl_net.casefold()) for item in self.entries}
        if len(bus_keys) != len(self.entries):
            raise ValueError("CAN peer-reference bus entries must be unique")
        checks = (
            (
                self.common_reference_bus_count,
                sum(item.disposition == "COMMON_REFERENCE" for item in self.entries),
                "common-reference",
            ),
            (
                self.incomplete_reference_bus_count,
                sum(
                    item.disposition in {"INCOMPLETE", "PARTIAL_SPLIT_REFERENCE_REVIEW"}
                    for item in self.entries
                ),
                "incomplete-reference",
            ),
            (
                self.split_reference_bus_count,
                sum(
                    item.disposition
                    in {
                        "SPLIT_REFERENCE_REVIEW",
                        "PARTIAL_SPLIT_REFERENCE_REVIEW",
                        "COMPONENT_PEER_REVIEW_COVERS",
                    }
                    for item in self.entries
                ),
                "split-reference",
            ),
            (
                self.candidate_group_count,
                sum(
                    item.disposition in {"SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"}
                    for item in self.entries
                ),
                "candidate",
            ),
            (
                self.component_peer_covered_bus_count,
                sum(item.disposition == "COMPONENT_PEER_REVIEW_COVERS" for item in self.entries),
                "component-peer-covered",
            ),
        )
        for actual, expected, label in checks:
            if actual != expected:
                raise ValueError(f"CAN peer-reference {label} count does not match entries")
        if self.candidate_group_count + self.component_peer_covered_bus_count != (
            self.split_reference_bus_count
        ):
            raise ValueError("CAN split-reference candidates and covered groups must balance")
        if self.candidate_sources is not None:
            if len(self.candidate_sources) != self.candidate_group_count:
                raise ValueError("CAN candidate sources must match the candidate count")
            source_keys = tuple(
                (item.canh_net.casefold(), item.canl_net.casefold())
                for item in self.candidate_sources
            )
            if len(source_keys) != len(set(source_keys)):
                raise ValueError("CAN candidate source line pairs must be unique")
            entries_by_key = {
                (item.canh_net.casefold(), item.canl_net.casefold()): item for item in self.entries
            }
            for source in self.candidate_sources:
                entry = entries_by_key.get((source.canh_net.casefold(), source.canl_net.casefold()))
                if (
                    entry is None
                    or entry.disposition != source.disposition
                    or entry.participants != source.participants
                    or entry.reference_nets != source.reference_nets
                    or entry.incomplete_references != source.incomplete_references
                ):
                    raise ValueError("CAN candidate sources must match retained coverage entries")
        if self.recognized_endpoint_count < sum(len(item.participants) for item in self.entries):
            raise ValueError("CAN peer-reference endpoint count cannot be below bus membership")
        expected_status = (
            "NO_SHARED_CAN_BUSES"
            if self.shared_can_bus_count == 0
            else "INCOMPLETE"
            if self.incomplete_reference_bus_count > 0
            else "EVALUATED"
        )
        if self.status != expected_status:
            raise ValueError("CAN peer-reference status does not match its evidence counts")
        return self
