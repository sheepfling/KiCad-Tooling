"""Typed source projections for I3C shared-bus reference reviews."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import CandidateEvidenceProjection
from .i3c_peer_reference_scan import I3cPeerReferenceReview, I3cPeerReferenceScan
from .peer_reference_candidate_keys import (
    I3cPeerBusKey,
    PeerReferenceCandidate,
    project_peer_reference_identity,
)


@dataclass(frozen=True, slots=True)
class I3cPeerReferenceFindingEvidence:
    """One I3C reference review and the scan that produced its endpoints."""

    scan: I3cPeerReferenceScan
    review: I3cPeerReferenceReview

    def __post_init__(self) -> None:
        if self.review not in self.scan.reviews:
            raise ValueError("I3C peer review must belong to its source scan")


_I3C_PEER_REFERENCE: DesignLintRuleId = "bus.i3c_peer_reference_review"


def project_i3c_peer_reference_evidence(
    source: I3cPeerReferenceFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project an exact I3C bus review into stable finding evidence fields."""
    bus = source.review
    endpoints = bus.endpoints
    identity = project_peer_reference_identity(I3cPeerBusKey(bus.sda_net, bus.scl_net))
    assignments = tuple(
        f"{item.reference}: {item.sda_pin} on {item.sda_net}; "
        f"{item.scl_pin} on {item.scl_net}; "
        + (
            f"{', '.join(pin.pin for pin in item.reference_pins)} on {item.reference_net}"
            if item.reference_net is not None
            else "reference assignment incomplete"
        )
        for item in endpoints
    )
    evidence = {
        **identity.evidence,
        "participants": tuple(item.reference for item in endpoints),
        "signal_pins": tuple(pin for item in endpoints for pin in (item.sda_pin, item.scl_pin)),
        "reference_assignments": assignments,
    }
    if bus.incomplete_references:
        evidence["incomplete_reference_evidence"] = bus.incomplete_references
    return CandidateEvidenceProjection(rule_id=_I3C_PEER_REFERENCE, evidence=evidence)


@dataclass(frozen=True, slots=True)
class I3cPeerReferenceCandidate(PeerReferenceCandidate):
    """I3C peer candidate retaining its scan, review, and SDA/SCL identity."""

    source_evidence: I3cPeerReferenceFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: I3cPeerReferenceFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> I3cPeerReferenceCandidate:
        projection = project_i3c_peer_reference_evidence(source_evidence)
        review = source_evidence.review
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            identity=I3cPeerBusKey(review.sda_net, review.scl_net),
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        PeerReferenceCandidate.__post_init__(self)
        projection = project_i3c_peer_reference_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("I3C peer fields must match their typed source projection")
