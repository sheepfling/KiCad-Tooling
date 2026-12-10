"""Typed source-bound coverage for mapped RS-485 peer reference review."""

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
    RepositoryPath,
    StrictModel,
)


class Rs485PeerReferencePairCoverage(StrictModel):
    """Applicability and reference disposition for one exact authored line pair."""

    bus_id: Identifier
    pair_id: Identifier
    line_1_net: NetName
    line_2_net: NetName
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
    def disposition_matches_evidence(self) -> Rs485PeerReferencePairCoverage:
        if self.line_1_net.casefold() == self.line_2_net.casefold():
            raise ValueError("RS-485 peer-reference line nets must be distinct")
        for values, label in (
            (self.participants, "participants"),
            (self.reference_nets, "reference nets"),
            (self.incomplete_references, "incomplete references"),
        ):
            if len({item.casefold() for item in values}) != len(values):
                raise ValueError(f"RS-485 peer-reference {label} must be unique")
        if not {item.casefold() for item in self.incomplete_references} <= {
            item.casefold() for item in self.participants
        }:
            raise ValueError("Incomplete RS-485 references must be pair participants")
        if self.disposition == "COMMON_REFERENCE" and (
            len(self.reference_nets) != 1 or self.incomplete_references
        ):
            raise ValueError("Common-reference RS-485 evidence needs one complete reference net")
        if self.disposition == "INCOMPLETE" and (
            not self.incomplete_references or len(self.reference_nets) > 1
        ):
            raise ValueError("Incomplete RS-485 evidence cannot already establish a split")
        if self.disposition == "SPLIT_REFERENCE_REVIEW" and (
            len(self.reference_nets) < 2 or self.incomplete_references
        ):
            raise ValueError("RS-485 split review needs two complete reference nets")
        if self.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW" and (
            len(self.reference_nets) < 2 or not self.incomplete_references
        ):
            raise ValueError("Partial RS-485 split review needs split and incomplete evidence")
        if self.disposition == "COMPONENT_PEER_REVIEW_COVERS" and (
            len(self.reference_nets) < 2 or self.incomplete_references
        ):
            raise ValueError("Covered RS-485 split evidence needs complete distinct reference nets")
        return self


class Rs485PeerReferencePinAssignmentEvidence(StrictModel):
    """One authored reference-pin expectation and its exact native assignment."""

    pin: Reference
    net: NetName | None
    expected_net: NetName


class Rs485PeerReferenceEndpointEvidence(StrictModel):
    """Retained line and reference assignments for one mapped endpoint."""

    endpoint_id: Identifier
    reference: Identifier
    kind: Literal["transceiver", "connector", "other"]
    line_1_pin: Reference
    line_1_net: NetName
    line_2_pin: Reference
    line_2_net: NetName
    reference_net: NetName | None
    reference_pins: tuple[Rs485PeerReferencePinAssignmentEvidence, ...] = ()
    reference_issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def assignments_match_endpoint(self) -> Rs485PeerReferenceEndpointEvidence:
        reference_key = self.reference.casefold()
        if (
            self.line_1_pin.rsplit(".", 1)[0].casefold() != reference_key
            or self.line_2_pin.rsplit(".", 1)[0].casefold() != reference_key
            or self.line_1_pin.casefold() == self.line_2_pin.casefold()
            or self.line_1_net.casefold() == self.line_2_net.casefold()
        ):
            raise ValueError("RS-485 endpoint line pins must match a distinct native pair")
        if any(
            item.pin.rsplit(".", 1)[0].casefold() != reference_key for item in self.reference_pins
        ):
            raise ValueError("RS-485 reference pins must belong to their endpoint")
        pin_keys = tuple(item.pin.casefold() for item in self.reference_pins)
        if len(pin_keys) != len(set(pin_keys)):
            raise ValueError("RS-485 reference-pin assignments must be unique")
        assigned = tuple(item.net for item in self.reference_pins)
        actual_nets = {item.casefold() for item in assigned if item is not None}
        complete_assignment = (
            bool(assigned)
            and all(item is not None for item in assigned)
            and len(actual_nets) == 1
            and all(
                item.net is not None and item.net.casefold() == item.expected_net.casefold()
                for item in self.reference_pins
            )
        )
        if complete_assignment:
            only_net = next(item for item in assigned if item is not None)
            if self.reference_net is None or self.reference_net.casefold() != only_net.casefold():
                raise ValueError("RS-485 reference net must match its retained pin assignments")
            if self.reference_issue is not None:
                raise ValueError("Complete RS-485 reference assignments cannot have an issue")
        elif self.reference_net is not None or self.reference_issue is None:
            raise ValueError("Incomplete RS-485 reference assignments need an issue and no net")
        return self


class Rs485PeerReferenceCandidateSource(StrictModel):
    """All retained native rows needed to rebuild one RS-485 review candidate."""

    bus_id: Identifier
    pair_id: Identifier
    line_1_net: NetName
    line_2_net: NetName
    endpoints: Annotated[tuple[Rs485PeerReferenceEndpointEvidence, ...], Field(min_length=2)]
    incomplete_references: tuple[Identifier, ...] = ()
    disposition: Literal["SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"]

    @model_validator(mode="after")
    def candidate_source_is_a_split_reference_pair(self) -> Rs485PeerReferenceCandidateSource:
        if self.line_1_net.casefold() == self.line_2_net.casefold():
            raise ValueError("RS-485 candidate line nets must be distinct")
        endpoint_keys = tuple(item.reference.casefold() for item in self.endpoints)
        if len(endpoint_keys) != len(set(endpoint_keys)):
            raise ValueError("RS-485 candidate endpoints must be unique")
        endpoint_ids = tuple(item.endpoint_id.casefold() for item in self.endpoints)
        if len(endpoint_ids) != len(set(endpoint_ids)):
            raise ValueError("RS-485 candidate endpoint IDs must be unique")
        if any(
            item.line_1_net.casefold() != self.line_1_net.casefold()
            or item.line_2_net.casefold() != self.line_2_net.casefold()
            for item in self.endpoints
        ):
            raise ValueError("RS-485 candidate endpoints must share the retained line pair")
        expected_incomplete = tuple(
            item.reference for item in self.endpoints if item.reference_issue is not None
        )
        if tuple(item.casefold() for item in self.incomplete_references) != tuple(
            item.casefold() for item in expected_incomplete
        ):
            raise ValueError("RS-485 incomplete references must match endpoint assignments")
        reference_nets = {
            item.reference_net.casefold()
            for item in self.endpoints
            if item.reference_net is not None
        }
        if len(reference_nets) < 2:
            raise ValueError("RS-485 peer-reference candidates need two reference nets")
        if (self.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW") != bool(
            self.incomplete_references
        ):
            raise ValueError("RS-485 split-reference disposition must match incomplete endpoints")
        return self

    @property
    def participants(self) -> tuple[Identifier, ...]:
        """Return retained endpoint references in scan order."""
        return tuple(item.reference for item in self.endpoints)

    @property
    def reference_nets(self) -> tuple[NetName, ...]:
        """Return distinct retained reference nets in stable order."""
        return tuple(
            sorted(
                {item.reference_net for item in self.endpoints if item.reference_net is not None},
                key=lambda item: (item.casefold(), item),
            )
        )


class Rs485PeerReferenceCoverageReport(StrictModel):
    """Source hashes, applicability, and finding counts for the RS-485 heuristic."""

    rule_id: Literal["bus.rs485_peer_reference_review"] = "bus.rs485_peer_reference_review"
    status: Literal[
        "NOT_CONFIGURED",
        "PENDING",
        "NOT_APPLICABLE",
        "NO_SHARED_ENDPOINTS",
        "INCOMPLETE",
        "EVALUATED",
    ]
    mode: Literal["review", "block", "off"]
    netlist_sha256: Digest
    authored_map_state: Literal["not_configured", "pending", "not_applicable", "required"]
    authored_map_path: RepositoryPath | None = None
    authored_map_source_sha256: Digest | None = None
    authored_rs485_map_sha256: Digest | None = None
    recognized_endpoint_count: NonNegativeCount = 0
    shared_pair_count: NonNegativeCount = 0
    common_reference_pair_count: NonNegativeCount = 0
    incomplete_reference_pair_count: NonNegativeCount = 0
    split_reference_pair_count: NonNegativeCount = 0
    candidate_group_count: NonNegativeCount = 0
    component_peer_covered_pair_count: NonNegativeCount = 0
    entries: tuple[Rs485PeerReferencePairCoverage, ...] = ()
    # None preserves the prior count-only wire contract for report schemas 1-19.
    candidate_sources: tuple[Rs485PeerReferenceCandidateSource, ...] | None = None

    @model_validator(mode="after")
    def source_and_counts_match(self) -> Rs485PeerReferenceCoverageReport:
        if (self.authored_map_path is None) != (self.authored_map_source_sha256 is None):
            raise ValueError("RS-485 map path and source hash must be recorded together")
        if (self.authored_map_state == "required") != (self.authored_rs485_map_sha256 is not None):
            raise ValueError("RS-485 map digest must match the authored map state")
        if self.shared_pair_count and self.authored_map_state != "required":
            raise ValueError("RS-485 shared pairs require an authored map")
        if self.candidate_sources and self.authored_map_state != "required":
            raise ValueError("RS-485 candidate sources require an authored map")
        if len(self.entries) != self.shared_pair_count:
            raise ValueError("RS-485 peer-reference entries must cover every shared pair")
        keys = {(item.bus_id.casefold(), item.pair_id.casefold()) for item in self.entries}
        if len(keys) != len(self.entries):
            raise ValueError("RS-485 peer-reference pair entries must be unique")
        expected_counts = (
            (
                self.common_reference_pair_count,
                sum(item.disposition == "COMMON_REFERENCE" for item in self.entries),
                "common-reference",
            ),
            (
                self.incomplete_reference_pair_count,
                sum(
                    item.disposition in {"INCOMPLETE", "PARTIAL_SPLIT_REFERENCE_REVIEW"}
                    for item in self.entries
                ),
                "incomplete-reference",
            ),
            (
                self.split_reference_pair_count,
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
                self.component_peer_covered_pair_count,
                sum(item.disposition == "COMPONENT_PEER_REVIEW_COVERS" for item in self.entries),
                "component-peer-covered",
            ),
        )
        for actual, expected, label in expected_counts:
            if actual != expected:
                raise ValueError(f"RS-485 peer-reference {label} count does not match entries")
        if self.candidate_group_count + self.component_peer_covered_pair_count != (
            self.split_reference_pair_count
        ):
            raise ValueError("RS-485 candidates and component-peer-covered pairs must balance")
        if self.candidate_sources is not None:
            if len(self.candidate_sources) != self.candidate_group_count:
                raise ValueError("RS-485 candidate sources must match the candidate count")
            source_keys = tuple(
                (item.bus_id.casefold(), item.pair_id.casefold()) for item in self.candidate_sources
            )
            if len(source_keys) != len(set(source_keys)):
                raise ValueError("RS-485 candidate source pairs must be unique")
            entries_by_key = {
                (item.bus_id.casefold(), item.pair_id.casefold()): item for item in self.entries
            }
            for source in self.candidate_sources:
                entry = entries_by_key.get((source.bus_id.casefold(), source.pair_id.casefold()))
                if (
                    entry is None
                    or entry.disposition != source.disposition
                    or entry.line_1_net.casefold() != source.line_1_net.casefold()
                    or entry.line_2_net.casefold() != source.line_2_net.casefold()
                    or entry.participants != source.participants
                    or entry.reference_nets != source.reference_nets
                    or entry.incomplete_references != source.incomplete_references
                ):
                    raise ValueError(
                        "RS-485 candidate sources must match retained coverage entries"
                    )
        if self.recognized_endpoint_count < len(
            {reference.casefold() for item in self.entries for reference in item.participants}
        ):
            raise ValueError("RS-485 recognized endpoint count cannot be below pair membership")
        expected_status = {
            "not_configured": "NOT_CONFIGURED",
            "pending": "PENDING",
            "not_applicable": "NOT_APPLICABLE",
        }.get(self.authored_map_state)
        if expected_status is None:
            expected_status = (
                "NO_SHARED_ENDPOINTS"
                if self.shared_pair_count == 0
                else "INCOMPLETE"
                if self.incomplete_reference_pair_count
                else "EVALUATED"
            )
        if self.status != expected_status:
            raise ValueError("RS-485 peer-reference status does not match its scope and evidence")
        return self
