"""Reconcile external-protection findings with exact coverage rows."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_protection_candidate_evidence import (
    MISMATCH_RULE_ID,
    UNREVIEWED_RULE_ID,
)
from .design_lint_protection_candidates import protection_candidates
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .external_protection_models import ExternalProtectionCoverageReport

_FINDING_MISMATCH = "External-protection findings must match source-bound coverage rows"
_PROTECTION_RULE_IDS = frozenset({MISMATCH_RULE_ID, UNREVIEWED_RULE_ID})


def validate_external_protection_findings(
    coverage: ExternalProtectionCoverageReport,
    findings: tuple[DesignLintFinding, ...],
    *,
    complete: bool,
) -> None:
    """Require every published finding to match its exact source-row projection."""
    if not complete:
        return

    validate_report_candidate_projection(
        findings,
        protection_candidates(coverage),
        _PROTECTION_RULE_IDS,
        _FINDING_MISMATCH,
    )
