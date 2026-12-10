"""Source-bound applicability coverage for serial peer-reference checks."""

from __future__ import annotations

import hashlib
from typing import Literal

from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .serial_participants import SerialPeerRosterContext
from .serial_peer_reference_models import (
    SerialPeerReferenceCandidateSource,
    SerialPeerReferenceCoverageReport,
    SerialPeerReferenceDomainEvidence,
    SerialPeerReferenceLabelLinkEvidence,
    SerialPeerReferenceLinkCoverageEntry,
    SerialPeerReferenceNativeLinkEvidence,
    SerialPeerReferencePinAssignmentEvidence,
)
from .serial_peer_reference_types import SerialPeerReferenceReview, SerialPeerReferenceScan


def _candidate_source(review: SerialPeerReferenceReview) -> SerialPeerReferenceCandidateSource:
    return SerialPeerReferenceCandidateSource(
        first_reference=review.first_reference,
        second_reference=review.second_reference,
        first_reference_domain=SerialPeerReferenceDomainEvidence(
            net=review.first_reference_domain.net,
            pins=tuple(
                SerialPeerReferencePinAssignmentEvidence(
                    pin=item.pin,
                    function=item.function,
                    electrical_type=item.electrical_type,
                    net=item.net,
                )
                for item in review.first_reference_domain.pins
            ),
        ),
        second_reference_domain=SerialPeerReferenceDomainEvidence(
            net=review.second_reference_domain.net,
            pins=tuple(
                SerialPeerReferencePinAssignmentEvidence(
                    pin=item.pin,
                    function=item.function,
                    electrical_type=item.electrical_type,
                    net=item.net,
                )
                for item in review.second_reference_domain.pins
            ),
        ),
        links=tuple(
            SerialPeerReferenceNativeLinkEvidence(
                output_reference=item.output_reference,
                output_pin=item.output_pin,
                output_function=item.output_function,
                output_type=item.output_type,
                input_reference=item.input_reference,
                input_pin=item.input_pin,
                input_function=item.input_function,
                input_type=item.input_type,
                net=item.net,
            )
            for item in review.links
        ),
        label_links=tuple(
            SerialPeerReferenceLabelLinkEvidence(
                channel=item.channel,
                tx_net=item.tx_net,
                rx_net=item.rx_net,
                first_reference=item.first_reference,
                second_reference=item.second_reference,
                first_tx_pin=item.first_tx_pin,
                second_tx_pin=item.second_tx_pin,
                first_rx_pin=item.first_rx_pin,
                second_rx_pin=item.second_rx_pin,
            )
            for item in review.label_links
        ),
    )


def serial_peer_reference_coverage(
    scan: SerialPeerReferenceScan,
    context: SerialPeerRosterContext,
    rule_modes: DesignLintRuleModeIndex,
    netlist_sha256: str,
) -> SerialPeerReferenceCoverageReport:
    """Bind serial reference applicability counts to the native source and policy."""
    rule_id: Literal["bus.serial_peer_reference_review"] = "bus.serial_peer_reference_review"
    mode = rule_modes.mode_for(rule_id)
    discovered = scan.native_peer_link_count + scan.label_peer_link_count
    status: Literal["NO_DIRECT_PEERS", "INCOMPLETE", "EVALUATED"] = (
        "NO_DIRECT_PEERS"
        if discovered == 0
        else "INCOMPLETE"
        if scan.incomplete_reference_link_count > 0
        else "EVALUATED"
    )
    map_sha256 = (
        hashlib.sha256(context.analysis.model_dump_json().encode("utf-8")).hexdigest()
        if context.analysis is not None
        else None
    )
    return SerialPeerReferenceCoverageReport(
        rule_id=rule_id,
        status=status,
        mode=mode,
        netlist_sha256=netlist_sha256,
        authored_map_state=context.state,
        authored_map_path=context.source_path,
        authored_map_source_sha256=context.source_sha256,
        authored_serial_peer_map_sha256=map_sha256,
        link_entries=tuple(
            SerialPeerReferenceLinkCoverageEntry(
                discovery_basis=entry.discovery_basis,
                first_reference=entry.first_reference,
                second_reference=entry.second_reference,
                signal_group=entry.signal_group,
                signal_nets=entry.signal_nets,
                signal_pins=entry.signal_pins,
                disposition=entry.disposition,
            )
            for entry in scan.link_entries
        ),
        candidate_sources=tuple(_candidate_source(item) for item in scan.reviews),
        native_peer_link_count=scan.native_peer_link_count,
        label_peer_link_count=scan.label_peer_link_count,
        supported_reference_link_count=scan.supported_reference_link_count,
        incomplete_reference_link_count=scan.incomplete_reference_link_count,
        common_reference_link_count=scan.common_reference_link_count,
        separate_reference_link_count=scan.separate_reference_link_count,
        mapped_separate_reference_link_count=scan.mapped_separate_reference_link_count,
        candidate_group_count=scan.candidate_group_count,
    )
