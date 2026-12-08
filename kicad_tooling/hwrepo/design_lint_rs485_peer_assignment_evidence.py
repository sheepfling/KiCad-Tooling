"""Typed source projection for RS-485 peer line-assignment review."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .rs485_peer_assignments import Rs485PeerAssignmentDivergence


def project_rs485_peer_assignment_evidence(
    source: Rs485PeerAssignmentDivergence,
) -> CandidateEvidenceProjection:
    """Project exact A/B assignments into stable report evidence."""
    return CandidateEvidenceProjection(
        rule_id="bus.rs485_peer_assignment_divergence",
        evidence={
            "shared_role": (source.shared_role,),
            "shared_net": (source.shared_net,),
            "complementary_role": (source.complementary_role,),
            "complementary_nets": source.complementary_nets,
            "participants": source.participants,
        },
    )


@dataclass(frozen=True, slots=True)
class Rs485PeerAssignmentCandidate(Candidate):
    """Internal finding retaining its typed RS-485 source assignments."""

    source_evidence: Rs485PeerAssignmentDivergence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: Rs485PeerAssignmentDivergence,
        *,
        subject: str,
        message: str,
    ) -> Rs485PeerAssignmentCandidate:
        projection = project_rs485_peer_assignment_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_rs485_peer_assignment_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("RS-485 peer assignment rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("RS-485 peer assignment evidence must match its source projection")
