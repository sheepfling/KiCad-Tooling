"""Bind mapped RS-485 peer-reference scans to policy and source coverage."""

from __future__ import annotations

from typing import Literal

from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .rs485_peer_reference_models import (
    Rs485PeerReferenceCandidateSource,
    Rs485PeerReferenceCoverageReport,
    Rs485PeerReferenceEndpointEvidence,
    Rs485PeerReferencePairCoverage,
    Rs485PeerReferencePinAssignmentEvidence,
)
from .rs485_peer_reference_types import Rs485PeerReferencePair, Rs485PeerReferenceScan


def rs485_peer_reference_coverage(
    scan: Rs485PeerReferenceScan,
    rule_modes: DesignLintRuleModeIndex,
    netlist_sha256: str,
    candidate_keys: frozenset[tuple[str, str]] | None = None,
) -> Rs485PeerReferenceCoverageReport:
    """Count mapped line-pair applicability, split references, and candidates."""
    rule_id = "bus.rs485_peer_reference_review"
    mode = rule_modes.mode_for(rule_id)
    entries = tuple(
        Rs485PeerReferencePairCoverage(
            bus_id=pair.bus_id,
            pair_id=pair.pair_id,
            line_1_net=pair.line_1_net,
            line_2_net=pair.line_2_net,
            participants=tuple(item.reference for item in pair.endpoints),
            reference_nets=tuple(
                sorted(
                    {
                        item.reference_net
                        for item in pair.endpoints
                        if item.reference_net is not None
                    },
                    key=lambda item: (item.casefold(), item),
                )
            ),
            incomplete_references=pair.incomplete_references,
            disposition=(
                "COMPONENT_PEER_REVIEW_COVERS"
                if candidate_keys is not None
                and pair.disposition == "SPLIT_REFERENCE_REVIEW"
                and (pair.bus_id.casefold(), pair.pair_id.casefold()) not in candidate_keys
                else pair.disposition
            ),
        )
        for pair in scan.pairs
    )
    candidate_sources = tuple(
        _candidate_source(pair)
        for pair in scan.reviews
        if candidate_keys is None
        or (pair.bus_id.casefold(), pair.pair_id.casefold()) in candidate_keys
    )
    status: Literal[
        "NOT_CONFIGURED",
        "PENDING",
        "NOT_APPLICABLE",
        "NO_SHARED_ENDPOINTS",
        "INCOMPLETE",
        "EVALUATED",
    ]
    if scan.map_state == "not_configured":
        status = "NOT_CONFIGURED"
    elif scan.map_state == "pending":
        status = "PENDING"
    elif scan.map_state == "not_applicable":
        status = "NOT_APPLICABLE"
    elif not entries:
        status = "NO_SHARED_ENDPOINTS"
    elif any(item.incomplete_references for item in entries):
        status = "INCOMPLETE"
    else:
        status = "EVALUATED"
    return Rs485PeerReferenceCoverageReport(
        status=status,
        mode=mode,
        netlist_sha256=netlist_sha256,
        authored_map_state=scan.map_state,
        authored_map_path=scan.source_path,
        authored_map_source_sha256=scan.source_sha256,
        authored_rs485_map_sha256=scan.analysis_sha256,
        recognized_endpoint_count=scan.recognized_endpoint_count,
        shared_pair_count=len(entries),
        common_reference_pair_count=sum(item.disposition == "COMMON_REFERENCE" for item in entries),
        incomplete_reference_pair_count=sum(
            item.disposition in {"INCOMPLETE", "PARTIAL_SPLIT_REFERENCE_REVIEW"} for item in entries
        ),
        split_reference_pair_count=sum(
            item.disposition
            in {
                "SPLIT_REFERENCE_REVIEW",
                "PARTIAL_SPLIT_REFERENCE_REVIEW",
                "COMPONENT_PEER_REVIEW_COVERS",
            }
            for item in entries
        ),
        candidate_group_count=sum(
            item.disposition in {"SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"}
            for item in entries
        ),
        component_peer_covered_pair_count=sum(
            item.disposition == "COMPONENT_PEER_REVIEW_COVERS" for item in entries
        ),
        entries=entries,
        candidate_sources=candidate_sources,
    )


def _candidate_source(pair: Rs485PeerReferencePair) -> Rs485PeerReferenceCandidateSource:
    """Retain every mapped endpoint and reference-pin assignment for one candidate."""
    if pair.disposition == "SPLIT_REFERENCE_REVIEW":
        source_disposition: Literal["SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"] = (
            "SPLIT_REFERENCE_REVIEW"
        )
    elif pair.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW":
        source_disposition = "PARTIAL_SPLIT_REFERENCE_REVIEW"
    else:
        raise ValueError("RS-485 candidate source requires a split-reference review pair")
    return Rs485PeerReferenceCandidateSource(
        bus_id=pair.bus_id,
        pair_id=pair.pair_id,
        line_1_net=pair.line_1_net,
        line_2_net=pair.line_2_net,
        endpoints=tuple(
            Rs485PeerReferenceEndpointEvidence(
                endpoint_id=endpoint.endpoint_id,
                reference=endpoint.reference,
                kind=endpoint.kind,
                line_1_pin=endpoint.line_1_pin,
                line_1_net=endpoint.line_1_net,
                line_2_pin=endpoint.line_2_pin,
                line_2_net=endpoint.line_2_net,
                reference_net=endpoint.reference_net,
                reference_pins=tuple(
                    Rs485PeerReferencePinAssignmentEvidence(
                        pin=pin.pin,
                        net=pin.net,
                        expected_net=pin.expected_net,
                    )
                    for pin in endpoint.reference_pins
                ),
                reference_issue=endpoint.reference_issue,
            )
            for endpoint in pair.endpoints
        ),
        incomplete_references=pair.incomplete_references,
        disposition=source_disposition,
    )
