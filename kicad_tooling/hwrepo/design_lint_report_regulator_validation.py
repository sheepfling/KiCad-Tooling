"""Reconcile regulator-feedback findings with exact coverage entries."""

from __future__ import annotations

from collections.abc import Mapping

from .design_lint_finding_models import DesignLintFinding
from .design_lint_regulator_candidate_evidence import (
    RULE_ID,
    RegulatorFeedbackFindingEvidence,
    project_regulator_feedback_evidence,
)
from .design_lint_regulator_candidates import regulator_feedback_candidates
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .regulator_feedback_models import RegulatorFeedbackCoverageReport

_FINDING_MISMATCH = "Regulator feedback findings must match source-bound coverage entries"
_RULE_IDS = frozenset({RULE_ID})


def validate_regulator_feedback_findings(
    coverage: RegulatorFeedbackCoverageReport,
    findings: tuple[DesignLintFinding, ...],
    *,
    complete: bool,
    require_candidate_projection: bool = False,
) -> None:
    """Validate legacy evidence or replay the complete versioned finding projection."""
    if not complete:
        return
    if require_candidate_projection:
        validate_report_candidate_projection(
            findings,
            regulator_feedback_candidates(coverage),
            _RULE_IDS,
            _FINDING_MISMATCH,
        )
        return

    expected_by_profile: dict[str, Mapping[str, tuple[str, ...]]] = {}
    source_profiles: set[str] = set()
    if coverage.status in {"COMPLETE", "INCOMPLETE"}:
        for entry in coverage.entries:
            if entry.id in source_profiles:
                raise ValueError(_FINDING_MISMATCH)
            source_profiles.add(entry.id)
            if entry.status == "COMPLETE":
                continue
            source = RegulatorFeedbackFindingEvidence(report=coverage, entry=entry)
            projection = project_regulator_feedback_evidence(source)
            expected_by_profile[entry.id] = projection.evidence

    actual = tuple(finding for finding in findings if finding.rule_id == RULE_ID)
    if len(actual) != len(expected_by_profile):
        raise ValueError(_FINDING_MISMATCH)
    unmatched = dict(expected_by_profile)
    for finding in actual:
        profile = finding.evidence.get("profile")
        if profile is None or len(profile) != 1:
            raise ValueError(_FINDING_MISMATCH)
        expected = unmatched.pop(profile[0], None)
        if expected is None or finding.evidence != expected:
            raise ValueError(_FINDING_MISMATCH)
    if unmatched:
        raise ValueError(_FINDING_MISMATCH)
