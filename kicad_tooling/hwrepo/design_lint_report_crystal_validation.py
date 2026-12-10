"""Reconcile crystal-network findings with their exact coverage entries."""

from __future__ import annotations

from collections.abc import Mapping

from .crystal_network_models import CrystalNetworkCoverageReport
from .design_lint_crystal_candidate_evidence import (
    RULE_ID,
    CrystalNetworkFindingEvidence,
    project_crystal_network_evidence,
)
from .design_lint_crystal_candidates import crystal_network_candidates
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import (
    ReportSchemaVersion,
    report_schema_is_at_least,
)

_FINDING_MISMATCH = "Crystal network findings must match source-bound coverage entries"
_RULE_IDS = frozenset({RULE_ID})


def validate_crystal_network_findings(
    coverage: CrystalNetworkCoverageReport,
    findings: tuple[DesignLintFinding, ...],
    *,
    complete: bool,
    schema_version: ReportSchemaVersion,
) -> None:
    """Replay current candidates and retain evidence-only compatibility for older reports."""
    if not complete:
        return
    if report_schema_is_at_least(schema_version, 43):
        if coverage.status in {"COMPLETE", "INCOMPLETE"}:
            oscillators = tuple(entry.oscillator_reference for entry in coverage.entries)
            if len(oscillators) != len(set(oscillators)):
                raise ValueError(_FINDING_MISMATCH)
        validate_report_candidate_projection(
            findings,
            crystal_network_candidates(coverage),
            _RULE_IDS,
            _FINDING_MISMATCH,
        )
        return

    expected_by_oscillator: dict[str, Mapping[str, tuple[str, ...]]] = {}
    if coverage.status in {"COMPLETE", "INCOMPLETE"}:
        for entry in coverage.entries:
            if entry.status == "COMPLETE":
                continue
            projection = project_crystal_network_evidence(
                CrystalNetworkFindingEvidence(report=coverage, entry=entry)
            )
            oscillator = projection.evidence["oscillator"]
            if len(oscillator) != 1 or oscillator[0] in expected_by_oscillator:
                raise ValueError(_FINDING_MISMATCH)
            expected_by_oscillator[oscillator[0]] = projection.evidence

    actual = tuple(finding for finding in findings if finding.rule_id == RULE_ID)
    if len(actual) != len(expected_by_oscillator):
        raise ValueError(_FINDING_MISMATCH)

    unmatched = dict(expected_by_oscillator)
    for finding in actual:
        oscillator = finding.evidence.get("oscillator")
        if oscillator is None or len(oscillator) != 1:
            raise ValueError(_FINDING_MISMATCH)
        expected = unmatched.pop(oscillator[0], None)
        if expected is None or finding.evidence != expected:
            raise ValueError(_FINDING_MISMATCH)
    if unmatched:
        raise ValueError(_FINDING_MISMATCH)
