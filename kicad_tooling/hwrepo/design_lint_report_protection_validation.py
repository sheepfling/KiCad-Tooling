"""Reconcile protection findings with their source-bound coverage entries."""

from collections import Counter

from .design_lint_finding_models import DesignLintFinding
from .design_lint_protection_candidate_evidence import (
    ProtectionMismatchFindingEvidence,
    UnreviewedProtectionFindingEvidence,
    project_protection_mismatch_evidence,
    project_unreviewed_protection_evidence,
)
from .external_protection_models import ExternalProtectionCoverageReport


def validate_protection_findings(
    coverage: ExternalProtectionCoverageReport, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Require exact projected evidence for each unresolved protection entry."""
    expected: Counter[tuple[str, tuple[tuple[str, tuple[str, ...]], ...]]] = Counter()
    if coverage.status in {"COMPLETE", "INCOMPLETE", "UNDECLARED"}:
        for entry in coverage.entries:
            if entry.status == "UNDECLARED":
                projection = project_unreviewed_protection_evidence(
                    UnreviewedProtectionFindingEvidence(coverage, entry)
                )
            elif entry.status in {"INCOMPLETE", "STALE"}:
                projection = project_protection_mismatch_evidence(
                    ProtectionMismatchFindingEvidence(coverage, entry)
                )
            else:
                continue
            expected[(projection.rule_id, tuple(sorted(projection.evidence.items())))] += 1
    actual = Counter(
        (finding.rule_id, tuple(sorted(finding.evidence.items())))
        for finding in findings
        if finding.rule_id
        in {"protection.unreviewed_interface_pin", "protection.mapped_device_mismatch"}
    )
    if expected != actual:
        raise ValueError("Protection findings must match source-bound coverage rows")
