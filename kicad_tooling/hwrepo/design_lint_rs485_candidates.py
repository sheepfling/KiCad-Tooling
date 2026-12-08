"""Translate RS-485 data-role and mapped peer-reference review evidence."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_rs485_generic_connector_candidates import (
    rs485_generic_connector_pair_review_candidates,
)
from .design_lint_rs485_peer_assignment_evidence import Rs485PeerAssignmentCandidate
from .design_lint_rs485_peer_candidate_evidence import (
    Rs485PeerReferenceCandidate,
    Rs485PeerReferenceFindingEvidence,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .rs485_ab_same_net import rs485_ab_same_net_candidates
from .rs485_data_label_mismatch import rs485_data_direction_label_candidates
from .rs485_line_label_mismatch import rs485_line_label_mismatch_candidates
from .rs485_line_named_rail import rs485_line_on_named_rail_candidates
from .rs485_peer_assignments import rs485_peer_assignment_divergences
from .rs485_peer_reference_types import Rs485PeerReferenceScan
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
    reference_candidates = (
        rs485_peer_reference_candidates(scan, component_peer_findings) if scan is not None else ()
    )
    return (
        *reference_candidates,
        *rs485_peer_assignment_candidates(observed),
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


def rs485_peer_assignment_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Build review prompts for asymmetric explicit RS-485 A/B assignments."""
    return tuple(
        Rs485PeerAssignmentCandidate.from_source_evidence(
            divergence,
            subject=(
                f"RS-485 {divergence.shared_role} {divergence.shared_net}: "
                "peer pair assignments diverge"
            ),
            message=(
                f"Fitted RS-485 transceivers share A/B role {divergence.shared_role} on "
                f"{divergence.shared_net}, but their {divergence.complementary_role} pins "
                f"use multiple nets ({', '.join(divergence.complementary_nets)}). Review "
                "whether the split bus segments or isolated endpoints are intentional; "
                "pin names do not establish bus membership or physical connectivity."
            ),
        )
        for divergence in rs485_peer_assignment_divergences(observed)
    )


def rs485_peer_reference_candidates(
    scan: Rs485PeerReferenceScan,
    component_peer_findings: tuple[Candidate, ...] = (),
) -> tuple[Candidate, ...]:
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
    found: list[Candidate] = []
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
