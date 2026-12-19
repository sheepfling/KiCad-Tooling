"""Shared validation for source-bound PCB net-class candidates."""

from .design_lint_types import Candidate, CandidateEvidenceProjection


def validate_netclass_candidate(
    candidate: Candidate,
    projection: CandidateEvidenceProjection,
    subject: str,
    message: str,
) -> None:
    Candidate.__post_init__(candidate)
    if (
        candidate.rule_id != projection.rule_id
        or candidate.subject != subject
        or candidate.message != message
        or candidate.evidence != projection.evidence
    ):
        raise ValueError("Net-class candidate fields must match source evidence")
