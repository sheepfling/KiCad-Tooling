"""Typed applicability coverage for shared-bus I2C reference review."""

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


class I2cPeerReferenceBusCoverage(StrictModel):
    """Source-bound state for one shared I2C SDA/SCL net pair."""

    sda_net: NetName
    scl_net: NetName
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
    def disposition_matches_evidence(self) -> I2cPeerReferenceBusCoverage:
        if self.sda_net.casefold() == self.scl_net.casefold():
            raise ValueError("I2C peer-reference signal nets must be distinct")
        if len({item.casefold() for item in self.participants}) != len(self.participants):
            raise ValueError("I2C peer-reference bus participants must be unique")
        if len({item.casefold() for item in self.reference_nets}) != len(self.reference_nets):
            raise ValueError("I2C peer-reference nets must be unique")
        if len({item.casefold() for item in self.incomplete_references}) != len(
            self.incomplete_references
        ):
            raise ValueError("Incomplete I2C peer-reference identities must be unique")
        if not {item.casefold() for item in self.incomplete_references} <= {
            item.casefold() for item in self.participants
        }:
            raise ValueError("Incomplete I2C references must be bus participants")
        if self.disposition == "COMMON_REFERENCE" and (
            len(self.reference_nets) != 1 or self.incomplete_references
        ):
            raise ValueError("Common-reference I2C evidence must be complete and use one net")
        if self.disposition == "INCOMPLETE" and not self.incomplete_references:
            raise ValueError("Incomplete I2C reference evidence must name an endpoint")
        if self.disposition == "SPLIT_REFERENCE_REVIEW" and (
            len(self.reference_nets) < 2 or self.incomplete_references
        ):
            raise ValueError("I2C split-reference review needs two complete reference nets")
        if self.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW" and (
            len(self.reference_nets) < 2 or not self.incomplete_references
        ):
            raise ValueError("Partial I2C split review needs split and incomplete evidence")
        if self.disposition == "COMPONENT_PEER_REVIEW_COVERS" and (
            len(self.reference_nets) < 2 or self.incomplete_references
        ):
            raise ValueError("Covered I2C split evidence needs complete distinct reference nets")
        return self


class I2cPeerReferencePinEvidence(StrictModel):
    """One exact native reference-pin assignment used by an I2C candidate."""

    pin: Reference
    function: NonEmptyText
    electrical_type: NonEmptyText
    net: NetName


class I2cPeerReferenceEndpointEvidence(StrictModel):
    """Native signal and reference assignments for one shared-bus endpoint."""

    reference: Identifier
    sda_pin: Reference
    scl_pin: Reference
    sda_net: NetName
    scl_net: NetName
    reference_net: NetName | None
    reference_pins: tuple[I2cPeerReferencePinEvidence, ...] = ()

    @model_validator(mode="after")
    def assignments_match_endpoint(self) -> I2cPeerReferenceEndpointEvidence:
        reference_key = self.reference.casefold()
        signal_pins = (self.sda_pin, self.scl_pin)
        if (
            any(pin.rsplit(".", 1)[0].casefold() != reference_key for pin in signal_pins)
            or self.sda_pin.casefold() == self.scl_pin.casefold()
            or self.sda_net.casefold() == self.scl_net.casefold()
        ):
            raise ValueError("I2C endpoint signal pins must match a distinct native SDA/SCL pair")
        reference_pin_keys = tuple(item.pin.casefold() for item in self.reference_pins)
        if any(
            item.pin.rsplit(".", 1)[0].casefold() != reference_key for item in self.reference_pins
        ) or len(reference_pin_keys) != len(set(reference_pin_keys)):
            raise ValueError("I2C reference pins must be unique assignments on their endpoint")
        assigned_nets = {item.net.casefold() for item in self.reference_pins}
        if self.reference_net is not None and (
            not assigned_nets or assigned_nets != {self.reference_net.casefold()}
        ):
            raise ValueError("I2C reference net must match its retained pin assignments")
        if self.reference_net is None and len(assigned_nets) == 1:
            raise ValueError(
                "A single I2C reference-pin net must resolve as the endpoint reference"
            )
        return self


class I2cPeerReferenceCandidateSource(StrictModel):
    """Complete endpoint evidence needed to rebuild one I2C review candidate."""

    sda_net: NetName
    scl_net: NetName
    endpoints: Annotated[tuple[I2cPeerReferenceEndpointEvidence, ...], Field(min_length=2)]
    incomplete_references: tuple[Identifier, ...] = ()
    disposition: Literal["SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"]

    @model_validator(mode="after")
    def candidate_matches_endpoints(self) -> I2cPeerReferenceCandidateSource:
        participants = tuple(item.reference.casefold() for item in self.endpoints)
        if len(participants) != len(set(participants)):
            raise ValueError("I2C candidate endpoints must be unique")
        if any(
            item.sda_net.casefold() != self.sda_net.casefold()
            or item.scl_net.casefold() != self.scl_net.casefold()
            for item in self.endpoints
        ):
            raise ValueError("I2C candidate endpoints must share the retained SDA/SCL pair")
        incomplete = tuple(
            item.reference.casefold() for item in self.endpoints if item.reference_net is None
        )
        if incomplete != tuple(item.casefold() for item in self.incomplete_references):
            raise ValueError("I2C incomplete references must match endpoint assignments")
        reference_nets = {
            item.reference_net.casefold()
            for item in self.endpoints
            if item.reference_net is not None
        }
        if len(reference_nets) < 2:
            raise ValueError("I2C candidates need at least two explicit reference nets")
        if (self.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW") != bool(incomplete):
            raise ValueError("I2C candidate disposition must match incomplete endpoints")
        return self

    @property
    def participants(self) -> tuple[Identifier, ...]:
        """Return endpoint references in the retained scan order."""
        return tuple(item.reference for item in self.endpoints)

    @property
    def reference_nets(self) -> tuple[NetName, ...]:
        """Return distinct exact reference nets in stable order."""
        return tuple(
            sorted(
                {item.reference_net for item in self.endpoints if item.reference_net is not None},
                key=lambda item: (item.casefold(), item),
            )
        )


class I2cPeerReferenceCoverageReport(StrictModel):
    """Applicability counts for the source-bound I2C reference heuristic."""

    rule_id: Literal["bus.i2c_peer_reference_review"]
    status: Literal["NO_SHARED_BUS_PEERS", "INCOMPLETE", "EVALUATED"]
    mode: Literal["review", "block", "off"]
    netlist_sha256: Digest
    recognized_endpoint_count: NonNegativeCount = 0
    shared_bus_count: NonNegativeCount = 0
    common_reference_bus_count: NonNegativeCount = 0
    incomplete_reference_bus_count: NonNegativeCount = 0
    split_reference_bus_count: NonNegativeCount = 0
    candidate_group_count: NonNegativeCount = 0
    component_peer_covered_bus_count: NonNegativeCount = 0
    entries: tuple[I2cPeerReferenceBusCoverage, ...] = ()
    candidate_sources: tuple[I2cPeerReferenceCandidateSource, ...] | None = None

    @model_validator(mode="after")
    def counts_match_evidence(self) -> I2cPeerReferenceCoverageReport:
        if len(self.entries) != self.shared_bus_count:
            raise ValueError("I2C peer-reference entries must cover every shared bus")
        bus_keys = {(item.sda_net.casefold(), item.scl_net.casefold()) for item in self.entries}
        if len(bus_keys) != len(self.entries):
            raise ValueError("I2C peer-reference bus entries must be unique")
        expected_counts = (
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
        for actual, expected, label in expected_counts:
            if actual != expected:
                raise ValueError(f"I2C peer-reference {label} count does not match entries")
        if self.candidate_group_count + self.component_peer_covered_bus_count != (
            self.split_reference_bus_count
        ):
            raise ValueError("I2C split-reference candidates and covered groups must balance")
        if self.candidate_sources is not None:
            candidates_by_key = {
                (item.sda_net.casefold(), item.scl_net.casefold()): item
                for item in self.entries
                if item.disposition in {"SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"}
            }
            source_keys = tuple(
                (item.sda_net.casefold(), item.scl_net.casefold())
                for item in self.candidate_sources
            )
            if len(source_keys) != len(set(source_keys)) or set(source_keys) != set(
                candidates_by_key
            ):
                raise ValueError("I2C candidate sources must match report candidates")
            for source in self.candidate_sources:
                entry = candidates_by_key[(source.sda_net.casefold(), source.scl_net.casefold())]
                if (
                    source.sda_net != entry.sda_net
                    or source.scl_net != entry.scl_net
                    or source.participants != entry.participants
                    or source.reference_nets != entry.reference_nets
                    or source.incomplete_references != entry.incomplete_references
                    or source.disposition != entry.disposition
                ):
                    raise ValueError("I2C candidate sources must match retained coverage entries")
        if self.recognized_endpoint_count < sum(len(item.participants) for item in self.entries):
            raise ValueError("I2C peer-reference endpoint count cannot be below bus membership")
        expected_status = (
            "NO_SHARED_BUS_PEERS"
            if self.shared_bus_count == 0
            else "INCOMPLETE"
            if self.incomplete_reference_bus_count > 0
            else "EVALUATED"
        )
        if self.status != expected_status:
            raise ValueError("I2C peer-reference status does not match its evidence counts")
        return self
