"""Reconcile RC findings with their source-bound coverage evidence."""

from collections import Counter

from .design_lint_finding_models import DesignLintFinding
from .design_lint_rc_filter_candidate_evidence import (
    RULE_ID,
    RcFilterFindingEvidence,
    project_rc_filter_evidence,
)
from .rc_filter_models import RcFilterCoverageReport


def validate_rc_filter_findings(
    coverage: RcFilterCoverageReport, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Require every open RC finding to retain the exact projected evidence."""
    expected = Counter(
        tuple(
            sorted(
                project_rc_filter_evidence(
                    RcFilterFindingEvidence(coverage, entry)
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
        raise ValueError("RC filter findings must match source-bound coverage rows")
