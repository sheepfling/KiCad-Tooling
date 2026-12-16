"""Reconcile crystal findings with source-bound coverage evidence."""

from collections import Counter

from .crystal_network_models import CrystalNetworkCoverageReport
from .design_lint_crystal_candidate_evidence import (
    RULE_ID,
    CrystalNetworkFindingEvidence,
    project_crystal_network_evidence,
)
from .design_lint_finding_models import DesignLintFinding


def validate_crystal_network_findings(
    coverage: CrystalNetworkCoverageReport, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Require exact projected evidence for each open crystal finding."""
    expected = Counter(
        tuple(
            sorted(
                project_crystal_network_evidence(
                    CrystalNetworkFindingEvidence(coverage, entry)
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
        raise ValueError("Crystal network findings must match source-bound coverage rows")
