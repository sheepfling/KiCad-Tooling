"""Shared internal value types for design-lint evaluation."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .finding_evidence import FindingEvidence, freeze_finding_evidence


@dataclass(frozen=True, slots=True)
class CandidateEvidenceProjection:
    """A rule-owned projection into the stable candidate report fields."""

    rule_id: DesignLintRuleId
    evidence: FindingEvidence

    def __post_init__(self) -> None:
        object.__setattr__(self, "evidence", freeze_finding_evidence(self.evidence))


@dataclass(frozen=True, slots=True)
class Candidate:
    rule_id: DesignLintRuleId
    subject: str
    message: str
    evidence: FindingEvidence

    def __post_init__(self) -> None:
        """Copy and freeze the report evidence at the candidate boundary."""
        object.__setattr__(self, "evidence", freeze_finding_evidence(self.evidence))
