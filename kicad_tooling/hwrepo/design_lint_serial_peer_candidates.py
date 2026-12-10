"""Translate serial-peer coverage, reference, and voltage reviews."""

from __future__ import annotations

from .design_lint_digital_peer_voltage_candidate_evidence import (
    digital_peer_voltage_finding_evidence,
)
from .design_lint_digital_peer_voltage_candidates import (
    digital_peer_voltage_candidates_from_sources,
)
from .design_lint_serial_peer_candidate_evidence import (
    SerialPeerCandidate,
    SerialPeerReferenceFindingEvidence,
    UnmappedSerialPeerFindingEvidence,
)
from .design_lint_types import Candidate
from .digital_peer_voltage_types import DigitalPeerVoltageLintContext, DigitalPeerVoltageScan
from .electrical_contract_source_binding import ElectricalContractSourceIdentity
from .netlist_contract_models import NetlistContract
from .serial_participants import SerialPeerRosterContext, unmapped_serial_peers
from .serial_peer_reference_models import SerialPeerReferenceCoverageReport
from .serial_peer_reference_types import (
    SerialLabelPeerLink,
    SerialNativePeerLink,
    SerialPeerReferenceLinkCoverage,
    SerialPeerReferenceReview,
    SerialPeerReferenceScan,
    SerialReferenceDomain,
    SerialReferencePinAssignment,
)


def serial_unmapped_peer_candidates(
    observed: NetlistContract,
    serial_scope: SerialPeerRosterContext,
) -> tuple[Candidate, ...]:
    """Build coverage prompts for likely serial peers missing from the roster."""
    found: list[Candidate] = []
    for peer in unmapped_serial_peers(observed, serial_scope):
        if serial_scope.state == "required":
            scope_text = "is not listed in the project serial-peer map"
        elif serial_scope.state == "pending":
            scope_text = "is a candidate while the project serial-peer review remains pending"
        elif serial_scope.state == "not_applicable":
            scope_text = (
                "is a candidate despite the project serial-peer review being marked not applicable"
            )
        else:
            scope_text = "has no configured project serial-peer map"
        found.append(
            SerialPeerCandidate.from_source_evidence(
                UnmappedSerialPeerFindingEvidence(peer, serial_scope),
                subject=(f"{peer.reference}: serial-peer map coverage ({peer.channel})"),
                message=(
                    f"{peer.reference} has "
                    + (
                        "assigned TX/RX-like pin functions"
                        if peer.discovery_basis == "pin_function"
                        else "assigned pins on explicitly UART/USART-labeled TX/RX nets"
                    )
                    + f" and {scope_text}. Review whether it is a missing logic-level UART "
                    "endpoint, an unused alternate function, or another interface. Net labels "
                    "are discovery clues only; this prompt does not assert that a peer or "
                    "connection is required."
                ),
            )
        )
    return tuple(found)


def serial_reference_candidates(
    serial_reference_scan: SerialPeerReferenceScan,
    serial_scope: SerialPeerRosterContext,
) -> tuple[Candidate, ...]:
    """Build source-bound serial reference-domain review prompts."""
    found: list[Candidate] = []
    for peer in serial_reference_scan.reviews:
        message = (
            "Source-bound UART TX and RX pins share a native signal net while their "
            "explicitly named reference pins use separate schematic nets. Review the "
            "approved interface requirement for a common reference, an explicit bond, "
            "or intentional isolation. This prompt does not establish board copper or "
            "off-board reference continuity."
        )
        if peer.label_links and not peer.links:
            message = (
                "Exact UART/USART TX and RX channel labels connect the same two fitted ICs, "
                "while their explicitly named reference pins use separate schematic nets. "
                "Review whether this is a direct peer or one segment of a translated path, "
                "and whether its references should be common, bonded, or intentionally "
                "separate. This prompt does not trace other components or establish board "
                "copper or off-board reference continuity."
            )
        found.append(
            SerialPeerCandidate.from_source_evidence(
                SerialPeerReferenceFindingEvidence(serial_reference_scan, peer, serial_scope),
                subject=(
                    f"{peer.first_reference} / {peer.second_reference}: serial reference-domain review"
                ),
                message=message,
            )
        )
    return tuple(found)


def serial_reference_candidates_from_coverage(
    coverage: SerialPeerReferenceCoverageReport,
) -> tuple[Candidate, ...]:
    """Rebuild serial reference candidates from source rows retained in a report."""
    if coverage.candidate_sources is None:
        raise ValueError("Serial peer-reference candidate source rows are not available")
    source_identity = None
    if coverage.authored_map_path is not None and coverage.authored_map_source_sha256 is not None:
        source_identity = ElectricalContractSourceIdentity(
            path=coverage.authored_map_path,
            sha256=coverage.authored_map_source_sha256,
        )
    elif coverage.authored_map_path is not None or coverage.authored_map_source_sha256 is not None:
        raise ValueError("Serial peer map path and source digest must be present together")
    scope = SerialPeerRosterContext(
        state=coverage.authored_map_state,
        source_identity=source_identity,
    )
    reviews = tuple(
        SerialPeerReferenceReview(
            first_reference=source.first_reference,
            second_reference=source.second_reference,
            first_reference_domain=SerialReferenceDomain(
                net=source.first_reference_domain.net,
                pins=tuple(
                    SerialReferencePinAssignment(
                        pin=item.pin,
                        function=item.function,
                        electrical_type=item.electrical_type,
                        net=item.net,
                    )
                    for item in source.first_reference_domain.pins
                ),
            ),
            second_reference_domain=SerialReferenceDomain(
                net=source.second_reference_domain.net,
                pins=tuple(
                    SerialReferencePinAssignment(
                        pin=item.pin,
                        function=item.function,
                        electrical_type=item.electrical_type,
                        net=item.net,
                    )
                    for item in source.second_reference_domain.pins
                ),
            ),
            links=tuple(
                SerialNativePeerLink(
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
                for item in source.links
            ),
            label_links=tuple(
                SerialLabelPeerLink(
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
                for item in source.label_links
            ),
        )
        for source in coverage.candidate_sources
    )
    scan = SerialPeerReferenceScan(
        reviews=reviews,
        link_entries=tuple(
            SerialPeerReferenceLinkCoverage(
                discovery_basis=item.discovery_basis,
                first_reference=item.first_reference,
                second_reference=item.second_reference,
                signal_group=item.signal_group,
                signal_nets=item.signal_nets,
                signal_pins=item.signal_pins,
                disposition=item.disposition,
            )
            for item in coverage.link_entries or ()
        ),
        native_peer_link_count=coverage.native_peer_link_count,
        label_peer_link_count=coverage.label_peer_link_count,
        supported_reference_link_count=coverage.supported_reference_link_count,
        incomplete_reference_link_count=coverage.incomplete_reference_link_count,
        common_reference_link_count=coverage.common_reference_link_count,
        separate_reference_link_count=coverage.separate_reference_link_count,
        mapped_separate_reference_link_count=coverage.mapped_separate_reference_link_count,
    )
    return serial_reference_candidates(scan, scope)


def serial_voltage_candidates(
    peer_voltage_scope: DigitalPeerVoltageLintContext,
    peer_voltage_scan: DigitalPeerVoltageScan,
) -> tuple[Candidate, ...]:
    """Build REVIEW prompts for mapped serial peers across named voltage domains."""
    sources = (
        digital_peer_voltage_finding_evidence(peer, peer_voltage_scope)
        for peer in peer_voltage_scan.reviews
        if peer.interface == "serial"
    )
    return digital_peer_voltage_candidates_from_sources(sources)
