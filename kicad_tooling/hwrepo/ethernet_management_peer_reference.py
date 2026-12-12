"""Review split reference domains on an exact shared Ethernet management bus."""

from __future__ import annotations

from .design_lint_ethernet_management_peer_reference_candidate_evidence import (
    RULE_ID,
    EthernetManagementPeerReferenceCandidate,
    EthernetManagementPeerReferenceSourceEvidence,
)
from .design_lint_types import Candidate
from .ethernet_management_peer_reference_scan import ethernet_management_peer_reference_groups
from .netlist_contract_models import NetlistContract
from .peer_reference_candidate_suppression import (
    component_peer_return_reference_evidence,
    component_peer_review_covers_references,
)


def ethernet_management_peer_reference_candidates(
    observed: NetlistContract,
    component_peer_findings: tuple[Candidate, ...] = (),
    *,
    reviewed_connector_references: tuple[str, ...] = (),
) -> tuple[Candidate, ...]:
    """Prompt when exact shared MDC/MDIO peers expose separate explicit returns.

    Only fitted U/IC components with complete native pin-number inventories and
    one unambiguous, distinct MDC/MDIO pair participate. The exact exported
    signal-net pair defines the candidate group; labels and reference names do
    not infer bus membership.
    """
    findings: list[Candidate] = []
    component_peer_return_evidence = component_peer_return_reference_evidence(
        component_peer_findings
    )
    for group in ethernet_management_peer_reference_groups(observed):
        endpoints = tuple((peer.reference, peer.reference_pins) for peer in group.peers)
        if component_peer_review_covers_references(endpoints, component_peer_return_evidence):
            continue
        source_evidence = EthernetManagementPeerReferenceSourceEvidence(
            observed=observed,
            group=group,
            component_peer_return_evidence=component_peer_return_evidence,
            reviewed_connector_references=reviewed_connector_references,
        )
        findings.append(
            EthernetManagementPeerReferenceCandidate.from_source_evidence(source_evidence)
        )
    return tuple(findings)


__all__ = ["RULE_ID", "ethernet_management_peer_reference_candidates"]
