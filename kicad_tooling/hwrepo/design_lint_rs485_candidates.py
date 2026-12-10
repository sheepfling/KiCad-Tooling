"""Translate RS-485 data-role and mapped peer-reference review evidence."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_rs485_generic_connector_candidates import (
    rs485_generic_connector_pair_review_candidates,
)
from .design_lint_rs485_peer_candidate_evidence import (
    Rs485PeerReferenceCandidate,
    Rs485PeerReferenceFindingEvidence,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .peer_reference_candidate_keys import PeerReferenceCandidateBatch
from .rs485_ab_same_net import rs485_ab_same_net_candidates
from .rs485_data_label_mismatch import rs485_data_direction_label_candidates
from .rs485_line_label_mismatch import rs485_line_label_mismatch_candidates
from .rs485_line_named_rail import rs485_line_on_named_rail_candidates
from .rs485_peer_reference_models import (
    Rs485PeerReferenceCandidateSource,
    Rs485PeerReferenceCoverageReport,
)
from .rs485_peer_reference_types import (
    Rs485PeerReferenceEndpoint,
    Rs485PeerReferencePair,
    Rs485PeerReferenceScan,
    Rs485ReferencePinAssignment,
)
from .rs485_same_net import rs485_data_input_output_same_net_candidates
from .rs485_signal_named_rail import rs485_signal_on_named_rail_candidates
from .rs485_unconnected_data_pins import rs485_unconnected_data_pin_candidates


def rs485_candidates(
    observed: NetlistContract,
    scan: Rs485PeerReferenceScan | None = None,
    component_peer_findings: tuple[Candidate, ...] = (),
    reviewed_connector_references: tuple[str, ...] = (),
    connector_coverage: ConnectorCoverageReport | None = None,
) -> tuple[Candidate, ...]:
    """Combine RS-485 data-role and mapped reference-review candidates."""
    return scan_rs485_candidates(
        observed,
        scan,
        component_peer_findings,
        reviewed_connector_references,
        connector_coverage,
    ).candidates


def scan_rs485_candidates(
    observed: NetlistContract,
    scan: Rs485PeerReferenceScan | None = None,
    component_peer_findings: tuple[Candidate, ...] = (),
    reviewed_connector_references: tuple[str, ...] = (),
    connector_coverage: ConnectorCoverageReport | None = None,
) -> PeerReferenceCandidateBatch:
    """Return RS-485 candidates and retain their typed peer-reference subset."""
    reference_candidates = (
        rs485_peer_reference_candidates(scan, component_peer_findings) if scan is not None else ()
    )
    candidates = (
        *reference_candidates,
        *rs485_data_direction_label_candidates(observed),
        *rs485_data_input_output_same_net_candidates(observed),
        *rs485_ab_same_net_candidates(observed),
        *rs485_line_label_mismatch_candidates(observed),
        *rs485_line_on_named_rail_candidates(observed),
        *rs485_signal_on_named_rail_candidates(observed),
        *rs485_unconnected_data_pin_candidates(observed),
        *rs485_generic_connector_pair_review_candidates(
            observed,
            reviewed_connector_references,
            connector_coverage,
        ),
    )
    return PeerReferenceCandidateBatch(candidates, reference_candidates)


def rs485_peer_reference_candidates(
    scan: Rs485PeerReferenceScan,
    component_peer_findings: tuple[Candidate, ...] = (),
) -> tuple[Rs485PeerReferenceCandidate, ...]:
    """Prompt on explicit reference-net splits among mapped fitted RS-485 peers."""
    component_assignments = {
        (pin.casefold(), nets[0].casefold())
        for finding in component_peer_findings
        if (
            finding.rule_id == "component.peer_power_pin_assignment_divergence"
            and finding.evidence.get("peer_role") == ("ground/return",)
        )
        for pin, nets in finding.evidence.items()
        if "." in pin and len(nets) == 1
    }
    found: list[Rs485PeerReferenceCandidate] = []
    for pair in scan.reviews:
        expected_assignments = {
            (pin.pin.casefold(), pin.net.casefold())
            for endpoint in pair.endpoints
            for pin in endpoint.reference_pins
            if pin.net is not None
        }
        if (
            pair.disposition == "SPLIT_REFERENCE_REVIEW"
            and expected_assignments
            and expected_assignments <= component_assignments
        ):
            continue
        participants = tuple(item.reference for item in pair.endpoints)
        found.append(
            Rs485PeerReferenceCandidate.from_source_evidence(
                Rs485PeerReferenceFindingEvidence(scan, pair),
                subject=(
                    f"RS-485 bus {pair.bus_id} pair {pair.pair_id}: {', '.join(participants)}"
                ),
                message=(
                    "Mapped fitted RS-485 endpoints share the exact native line pair, and at "
                    "least two have explicit reference pins on separate nets. Review the "
                    "approved common, bonded, or isolated reference policy; this heuristic "
                    "does not require a common return or prove physical continuity."
                ),
            )
        )
    return tuple(found)


def rs485_peer_reference_candidates_from_coverage(
    coverage: Rs485PeerReferenceCoverageReport,
) -> tuple[Rs485PeerReferenceCandidate, ...]:
    """Rebuild persisted RS-485 candidates from exact report-retained source rows."""
    if coverage.candidate_sources is None:
        raise ValueError("RS-485 peer-reference candidate source rows are not available")
    scan = Rs485PeerReferenceScan(
        map_state=coverage.authored_map_state,
        source_path=coverage.authored_map_path,
        source_sha256=coverage.authored_map_source_sha256,
        analysis_sha256=coverage.authored_rs485_map_sha256,
        recognized_endpoint_count=coverage.recognized_endpoint_count,
        pairs=tuple(_pair_from_candidate_source(source) for source in coverage.candidate_sources),
    )
    return rs485_peer_reference_candidates(scan)


def _pair_from_candidate_source(
    source: Rs485PeerReferenceCandidateSource,
) -> Rs485PeerReferencePair:
    """Restore typed scan rows from one validated report source record."""
    return Rs485PeerReferencePair(
        bus_id=source.bus_id,
        pair_id=source.pair_id,
        line_1_net=source.line_1_net,
        line_2_net=source.line_2_net,
        endpoints=tuple(
            Rs485PeerReferenceEndpoint(
                endpoint_id=item.endpoint_id,
                reference=item.reference,
                kind=item.kind,
                line_1_pin=item.line_1_pin,
                line_2_pin=item.line_2_pin,
                line_1_net=item.line_1_net,
                line_2_net=item.line_2_net,
                reference_net=item.reference_net,
                reference_pins=tuple(
                    Rs485ReferencePinAssignment(
                        pin=pin.pin,
                        net=pin.net,
                        expected_net=pin.expected_net,
                    )
                    for pin in item.reference_pins
                ),
                reference_issue=item.reference_issue,
            )
            for item in source.endpoints
        ),
        incomplete_references=source.incomplete_references,
        disposition=source.disposition,
    )
