"""Reconcile RC-filter findings with exact coverage rows."""

from __future__ import annotations

from collections.abc import Mapping

from .design_lint_finding_models import DesignLintFinding
from .design_lint_rc_filter_candidate_evidence import (
    RULE_ID,
    RcFilterFindingEvidence,
    project_rc_filter_evidence,
)
from .design_lint_rc_filter_candidates import rc_filter_candidates
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import (
    ReportSchemaVersion,
    report_schema_is_at_least,
)
from .rc_filter_models import RcFilterCoverageReport

_FINDING_MISMATCH = "RC-filter findings must match source-bound coverage entries"
_RULE_IDS = frozenset({RULE_ID})


def validate_rc_filter_findings(
    coverage: RcFilterCoverageReport,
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
            profile_ids = tuple(entry.id for entry in coverage.entries)
            if len(profile_ids) != len(set(profile_ids)):
                raise ValueError(_FINDING_MISMATCH)
        validate_report_candidate_projection(
            findings,
            rc_filter_candidates(coverage),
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
            source = RcFilterFindingEvidence(report=coverage, entry=entry)
            projection = project_rc_filter_evidence(source)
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
