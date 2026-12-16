"""Reconcile regulator findings with source-bound coverage evidence."""

from collections import Counter

from .design_lint_finding_models import DesignLintFinding
from .design_lint_regulator_candidate_evidence import (
    RULE_ID,
    RegulatorFeedbackFindingEvidence,
    project_regulator_feedback_evidence,
)
from .regulator_feedback_models import RegulatorFeedbackCoverageReport


def validate_regulator_feedback_findings(
    coverage: RegulatorFeedbackCoverageReport, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Require exact projected evidence for each open regulator finding."""
    expected = Counter(
        tuple(
            sorted(
                project_regulator_feedback_evidence(
                    RegulatorFeedbackFindingEvidence(coverage, entry)
                ).evidence.items()
            )
        )
        for entry in coverage.entries
        if coverage.status in {"COMPLETE", "INCOMPLETE"} and entry.status != "COMPLETE"
    )
    actual = Counter(
        tuple(sorted(finding.evidence.items()))
        for finding in findings
        if finding.rule_id == RULE_ID
    )
    if expected != actual:
        raise ValueError("Regulator feedback findings must match source-bound coverage rows")
