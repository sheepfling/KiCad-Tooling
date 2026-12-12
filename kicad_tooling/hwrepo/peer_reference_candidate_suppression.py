"""Suppress duplicate peer-reference prompts with typed component evidence."""

from __future__ import annotations

from collections.abc import Sequence

from .design_lint_component_peer_candidate_evidence import (
    PeerPowerPinDivergenceCandidate,
    PeerPowerPinDivergenceEvidence,
)
from .design_lint_types import Candidate
from .peer_reference_assignments import PeerReferencePinAssignment


def component_peer_return_reference_evidence(
    findings: Sequence[Candidate],
) -> tuple[PeerPowerPinDivergenceEvidence, ...]:
    """Select typed recognized-return evidence from component-peer findings."""
    return tuple(
        finding.source_evidence
        for finding in findings
        if isinstance(finding, PeerPowerPinDivergenceCandidate)
        and finding.source_evidence.divergence.role == "ground/return"
    )


def component_peer_review_covers_references(
    endpoints: Sequence[tuple[str, tuple[PeerReferencePinAssignment, ...]]],
    findings: Sequence[PeerPowerPinDivergenceEvidence],
) -> bool:
    """Return whether typed component-peer findings cover each split return."""
    assignments: dict[str, set[str]] = {}
    for finding in findings:
        divergence = finding.divergence
        if divergence.role != "ground/return":
            continue
        for pin, nets in divergence.assignments.items():
            if "." in pin and len(nets) == 1:
                assignments.setdefault(pin.casefold(), set()).add(nets[0].casefold())

    covered: dict[str, set[str]] = {}
    for reference, pins in endpoints:
        for pin in pins:
            if pin.net.casefold() in assignments.get(pin.pin.casefold(), set()):
                covered.setdefault(reference.casefold(), set()).add(pin.net.casefold())
    return (
        len(covered) == len(endpoints)
        and len({net for nets in covered.values() for net in nets}) > 1
    )
