"""Typed source-bound reports for serial peer-reference review."""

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


class SerialPeerReferenceLinkCoverageEntry(StrictModel):
    """Identity and disposition for one discovered native or label-based serial link."""

    discovery_basis: Literal["native_function", "channel_label"]
    first_reference: Identifier
    second_reference: Identifier
    signal_group: NonEmptyText
    signal_nets: Annotated[tuple[NetName, ...], Field(min_length=1)]
    signal_pins: Annotated[tuple[Reference, ...], Field(min_length=2)]
    disposition: Literal[
        "INCOMPLETE",
        "COMMON_REFERENCE",
        "SEPARATE_REFERENCE_REVIEW",
        "MAP_COVERED_SEPARATE_REFERENCE",
    ]

    @model_validator(mode="after")
    def link_identity_is_consistent(self) -> SerialPeerReferenceLinkCoverageEntry:
        if self.first_reference.casefold() == self.second_reference.casefold():
            raise ValueError("Serial peer-reference links must join two different components")
        if self.discovery_basis == "native_function" and (
            len(self.signal_nets) != 1 or len(self.signal_pins) != 2
        ):
            raise ValueError("Native-function serial links need one net and two pins")
        if self.discovery_basis == "channel_label" and (
            len(self.signal_nets) != 2 or len(self.signal_pins) != 4
        ):
            raise ValueError("Channel-label serial links need two nets and four pins")
        return self


class SerialPeerReferencePinAssignmentEvidence(StrictModel):
    """One explicit native pin assignment that establishes a reference domain."""

    pin: Reference
    function: NonEmptyText
    electrical_type: NonEmptyText
    net: NetName


class SerialPeerReferenceDomainEvidence(StrictModel):
    """Named reference net and the exact assigned pins that support it."""

    net: NetName
    pins: Annotated[tuple[SerialPeerReferencePinAssignmentEvidence, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def pin_assignments_match_domain(self) -> SerialPeerReferenceDomainEvidence:
        if len({item.pin.casefold() for item in self.pins}) != len(self.pins):
            raise ValueError("Serial reference-domain pins must be unique")
        if any(item.net.casefold() != self.net.casefold() for item in self.pins):
            raise ValueError("Serial reference-domain pins must use the named net")
        return self


class SerialPeerReferenceNativeLinkEvidence(StrictModel):
    """Complete directional native TX-to-RX assignment for a serial peer link."""

    output_reference: Identifier
    output_pin: Reference
    output_function: NonEmptyText
    output_type: NonEmptyText
    input_reference: Identifier
    input_pin: Reference
    input_function: NonEmptyText
    input_type: NonEmptyText
    net: NetName

    @model_validator(mode="after")
    def pins_match_endpoints(self) -> SerialPeerReferenceNativeLinkEvidence:
        if (
            self.output_reference.casefold() == self.input_reference.casefold()
            or self.output_pin.rsplit(".", 1)[0].casefold() != self.output_reference.casefold()
            or self.input_pin.rsplit(".", 1)[0].casefold() != self.input_reference.casefold()
        ):
            raise ValueError("Serial native-link pins must match distinct endpoints")
        return self


class SerialPeerReferenceLabelLinkEvidence(StrictModel):
    """Complete exact TX/RX label link between two serial peer endpoints."""

    channel: NonEmptyText
    tx_net: NetName
    rx_net: NetName
    first_reference: Identifier
    second_reference: Identifier
    first_tx_pin: Reference
    second_tx_pin: Reference
    first_rx_pin: Reference
    second_rx_pin: Reference

    @model_validator(mode="after")
    def pins_match_endpoints(self) -> SerialPeerReferenceLabelLinkEvidence:
        if (
            self.first_reference.casefold() == self.second_reference.casefold()
            or self.first_tx_pin.rsplit(".", 1)[0].casefold() != self.first_reference.casefold()
            or self.first_rx_pin.rsplit(".", 1)[0].casefold() != self.first_reference.casefold()
            or self.second_tx_pin.rsplit(".", 1)[0].casefold() != self.second_reference.casefold()
            or self.second_rx_pin.rsplit(".", 1)[0].casefold() != self.second_reference.casefold()
        ):
            raise ValueError("Serial label-link pins must match distinct endpoints")
        return self


class SerialPeerReferenceCandidateSource(StrictModel):
    """All native rows needed to rebuild one direct-reference candidate."""

    first_reference: Identifier
    second_reference: Identifier
    first_reference_domain: SerialPeerReferenceDomainEvidence
    second_reference_domain: SerialPeerReferenceDomainEvidence
    links: tuple[SerialPeerReferenceNativeLinkEvidence, ...] = ()
    label_links: tuple[SerialPeerReferenceLabelLinkEvidence, ...] = ()

    @model_validator(mode="after")
    def source_is_a_separate_reference_review(self) -> SerialPeerReferenceCandidateSource:
        if self.first_reference.casefold() == self.second_reference.casefold():
            raise ValueError("Serial peer-reference candidate endpoints must be distinct")
        if (
            len({self.first_reference.casefold(), self.second_reference.casefold()}) != 2
            or self.first_reference_domain.net.casefold()
            == self.second_reference_domain.net.casefold()
        ):
            raise ValueError("Serial peer-reference candidate needs separate reference nets")
        endpoint_keys = {self.first_reference.casefold(), self.second_reference.casefold()}
        for reference, domain in (
            (self.first_reference, self.first_reference_domain),
            (self.second_reference, self.second_reference_domain),
        ):
            if any(
                pin.pin.rsplit(".", 1)[0].casefold() != reference.casefold() for pin in domain.pins
            ):
                raise ValueError("Serial reference-domain pins must match candidate endpoints")
        if any(
            {item.output_reference.casefold(), item.input_reference.casefold()} != endpoint_keys
            for item in self.links
        ):
            raise ValueError("Serial native links must join the candidate endpoints")
        if any(
            {item.first_reference.casefold(), item.second_reference.casefold()} != endpoint_keys
            for item in self.label_links
        ):
            raise ValueError("Serial label links must join the candidate endpoints")
        if not self.links and not self.label_links:
            raise ValueError("Serial peer-reference candidate needs a source signal link")
        link_keys = {
            (
                item.net.casefold(),
                item.output_pin.casefold(),
                item.input_pin.casefold(),
            )
            for item in self.links
        }
        if len(link_keys) != len(self.links):
            raise ValueError("Serial peer-reference native links must be unique")
        label_keys = {
            (item.channel.casefold(), item.tx_net.casefold(), item.rx_net.casefold())
            for item in self.label_links
        }
        if len(label_keys) != len(self.label_links):
            raise ValueError("Serial peer-reference label links must be unique")
        return self


class SerialPeerReferenceCoverageReport(StrictModel):
    """Source-bound applicability counts for the direct UART reference heuristic."""

    rule_id: Literal["bus.serial_peer_reference_review"]
    status: Literal["NO_DIRECT_PEERS", "INCOMPLETE", "EVALUATED"]
    mode: Literal["review", "block", "off"]
    netlist_sha256: Digest
    authored_map_state: Literal["not_configured", "pending", "not_applicable", "required"]
    authored_map_path: RepositoryPath | None = None
    authored_map_source_sha256: Digest | None = None
    authored_serial_peer_map_sha256: Digest | None = None
    # Optional for compatibility with earlier schema-version-2 reports.
    link_entries: tuple[SerialPeerReferenceLinkCoverageEntry, ...] | None = None
    # None preserves the older count-only representation for report schemas 1-17.
    candidate_sources: tuple[SerialPeerReferenceCandidateSource, ...] | None = None
    native_peer_link_count: NonNegativeCount = 0
    label_peer_link_count: NonNegativeCount = 0
    supported_reference_link_count: NonNegativeCount = 0
    incomplete_reference_link_count: NonNegativeCount = 0
    common_reference_link_count: NonNegativeCount = 0
    separate_reference_link_count: NonNegativeCount = 0
    mapped_separate_reference_link_count: NonNegativeCount = 0
    candidate_group_count: NonNegativeCount = 0

    @model_validator(mode="after")
    def counts_match_scope(self) -> SerialPeerReferenceCoverageReport:
        if (self.authored_map_path is None) != (self.authored_map_source_sha256 is None):
            raise ValueError("Serial peer map path and source hash must be recorded together")
        if (self.authored_map_state == "required") != (
            self.authored_serial_peer_map_sha256 is not None
        ):
            raise ValueError("Serial peer map hash must match the authored map state")
        if self.candidate_sources is not None:
            if self.link_entries is None:
                raise ValueError("Serial candidate sources require retained link entries")
            if len(self.candidate_sources) != self.candidate_group_count:
                raise ValueError("Serial candidate sources must match their candidate count")
            candidate_keys = {
                (item.first_reference.casefold(), item.second_reference.casefold())
                for item in self.candidate_sources
            }
            if len(candidate_keys) != len(self.candidate_sources):
                raise ValueError("Serial candidate source endpoint pairs must be unique")
            source_link_keys = {
                (
                    "native_function",
                    item.output_reference.casefold(),
                    item.input_reference.casefold(),
                    item.net.casefold(),
                    (item.net.casefold(),),
                    (item.output_pin.casefold(), item.input_pin.casefold()),
                    "SEPARATE_REFERENCE_REVIEW",
                )
                for source in self.candidate_sources
                for item in source.links
            } | {
                (
                    "channel_label",
                    item.first_reference.casefold(),
                    item.second_reference.casefold(),
                    item.channel.casefold(),
                    (item.tx_net.casefold(), item.rx_net.casefold()),
                    (
                        item.first_tx_pin.casefold(),
                        item.second_tx_pin.casefold(),
                        item.first_rx_pin.casefold(),
                        item.second_rx_pin.casefold(),
                    ),
                    "SEPARATE_REFERENCE_REVIEW",
                )
                for source in self.candidate_sources
                for item in source.label_links
            }
            if len(source_link_keys) != sum(
                len(source.links) + len(source.label_links) for source in self.candidate_sources
            ):
                raise ValueError("Serial candidate source links must be unique")
            retained_link_keys = {
                (
                    item.discovery_basis,
                    item.first_reference.casefold(),
                    item.second_reference.casefold(),
                    item.signal_group.casefold(),
                    tuple(net.casefold() for net in item.signal_nets),
                    tuple(pin.casefold() for pin in item.signal_pins),
                    item.disposition,
                )
                for item in self.link_entries
            }
            if not source_link_keys <= retained_link_keys:
                raise ValueError("Serial candidate source links must match retained link entries")
        discovered = self.native_peer_link_count + self.label_peer_link_count
        if self.link_entries is not None:
            if len(self.link_entries) != discovered:
                raise ValueError("Serial link entries must account for every discovered peer link")
            entry_keys = {
                (
                    item.discovery_basis,
                    item.first_reference.casefold(),
                    item.second_reference.casefold(),
                    item.signal_group.casefold(),
                    item.signal_nets,
                    item.signal_pins,
                )
                for item in self.link_entries
            }
            if len(entry_keys) != len(self.link_entries):
                raise ValueError("Serial peer-reference link entries must be unique")
            if self.native_peer_link_count != sum(
                item.discovery_basis == "native_function" for item in self.link_entries
            ):
                raise ValueError("Native serial link count must match coverage entries")
            if self.label_peer_link_count != sum(
                item.discovery_basis == "channel_label" for item in self.link_entries
            ):
                raise ValueError("Serial label link count must match coverage entries")
            if self.incomplete_reference_link_count != sum(
                item.disposition == "INCOMPLETE" for item in self.link_entries
            ):
                raise ValueError("Incomplete serial link count must match coverage entries")
            if self.common_reference_link_count != sum(
                item.disposition == "COMMON_REFERENCE" for item in self.link_entries
            ):
                raise ValueError("Common-reference serial link count must match coverage entries")
            if self.separate_reference_link_count != sum(
                item.disposition in {"SEPARATE_REFERENCE_REVIEW", "MAP_COVERED_SEPARATE_REFERENCE"}
                for item in self.link_entries
            ):
                raise ValueError("Separate-reference serial link count must match coverage entries")
            if self.mapped_separate_reference_link_count != sum(
                item.disposition == "MAP_COVERED_SEPARATE_REFERENCE" for item in self.link_entries
            ):
                raise ValueError("Map-covered serial link count must match coverage entries")
            if self.candidate_group_count > sum(
                item.disposition == "SEPARATE_REFERENCE_REVIEW" for item in self.link_entries
            ):
                raise ValueError("Serial review groups need uncovered separate-reference links")
        if discovered != (
            self.supported_reference_link_count + self.incomplete_reference_link_count
        ):
            raise ValueError(
                "Serial reference evidence must account for every discovered peer link"
            )
        if self.supported_reference_link_count != (
            self.common_reference_link_count + self.separate_reference_link_count
        ):
            raise ValueError("Serial common and separate reference counts must balance")
        if self.mapped_separate_reference_link_count > self.separate_reference_link_count:
            raise ValueError("Map-covered serial links cannot exceed separate-reference links")
        if self.candidate_group_count > (
            self.separate_reference_link_count - self.mapped_separate_reference_link_count
        ):
            raise ValueError("Serial review groups need uncovered separate-reference links")
        expected_status = (
            "NO_DIRECT_PEERS"
            if discovered == 0
            else "INCOMPLETE"
            if self.incomplete_reference_link_count > 0
            else "EVALUATED"
        )
        if self.status != expected_status:
            raise ValueError("Serial peer-reference coverage status does not match its counts")
        return self
