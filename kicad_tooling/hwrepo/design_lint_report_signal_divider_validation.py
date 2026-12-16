"""Reconcile signal-divider findings with source-bound coverage evidence."""

from collections import Counter

from .design_lint_finding_models import DesignLintFinding
from .design_lint_signal_divider_evidence import (
    RULE_ID,
    SignalDividerFindingEvidence,
    project_signal_divider_evidence,
)
from .signal_divider_models import SignalDividerCoverageReport


def validate_signal_divider_findings(
    coverage: SignalDividerCoverageReport, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Require exact projected evidence for each open signal-divider finding."""
    expected = Counter(
        tuple(
            sorted(
                project_signal_divider_evidence(
                    SignalDividerFindingEvidence(coverage, entry)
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
        raise ValueError("Signal-divider findings must match source-bound coverage rows")
