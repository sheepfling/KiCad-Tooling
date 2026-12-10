"""Review generic component peer pins open on only part of a fitted group."""

from __future__ import annotations

from .component_peer_pin_scan import PeerPinAssignmentScan
from .design_lint_component_peer_open_candidate_evidence import (
    GenericComponentPeerOpenCandidate,
    GenericComponentPeerOpenScanEvidence,
    generic_component_peer_open_prompt_fields,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract


def mixed_open_generic_component_peer_pin_candidates(
    scan: PeerPinAssignmentScan,
    *,
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
) -> tuple[Candidate, ...]:
    """Prompt when two peers agree on one net and another equivalent pin is open."""
    source_scan = GenericComponentPeerOpenScanEvidence.from_scan(
        observed=observed,
        scan=scan,
        declared_references=declared_references,
        rule_id="component.generic_peer_pin_mixed_open",
    )
    candidates: list[Candidate] = []
    for group in scan.outliers:
        subject, message = generic_component_peer_open_prompt_fields(
            "component.generic_peer_pin_mixed_open", group
        )
        candidates.append(
            GenericComponentPeerOpenCandidate.from_source_evidence(
                source_scan.for_outlier(group),
                subject=subject,
                message=message,
            )
        )
    return tuple(candidates)
