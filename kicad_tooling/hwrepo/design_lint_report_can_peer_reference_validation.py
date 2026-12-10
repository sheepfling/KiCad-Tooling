"""Reconcile CAN peer-reference findings with report-retained source rows."""

from __future__ import annotations

from .can_peer_reference_models import CanPeerReferenceCoverageReport
from .design_lint_can_candidates import can_peer_reference_candidates_from_coverage
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_rule_types import DesignLintRuleId
from .model_primitives import Digest

_RULE_ID: DesignLintRuleId = "bus.can_peer_reference_review"
_RULE_IDS: frozenset[DesignLintRuleId] = frozenset({_RULE_ID})
_FINDING_MISMATCH = "CAN peer-reference findings must match retained source rows"
_SOURCE_REQUIRED = "Design-lint schema v19+ requires CAN peer-reference candidate sources"


def validate_can_peer_reference_findings(
    coverage: CanPeerReferenceCoverageReport | None,
    findings: tuple[DesignLintFinding, ...],
    netlist_sha256: Digest | None,
    *,
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Validate legacy counts or exact CAN source-to-finding projections."""
    can_findings = tuple(finding for finding in findings if finding.rule_id == _RULE_ID)
    if coverage is None:
        if can_findings:
            raise ValueError("CAN peer-reference findings require retained coverage")
        return
    if coverage.netlist_sha256 != netlist_sha256:
        raise ValueError("CAN peer-reference coverage must use this report's netlist")
    if require_source_rows and coverage.candidate_sources is None:
        raise ValueError(_SOURCE_REQUIRED)
    if not complete:
        return
    if coverage.candidate_sources is None:
        if len(can_findings) != coverage.candidate_group_count:
            raise ValueError("CAN peer-reference candidate counts must match report findings")
        return
    validate_report_candidate_projection(
        findings,
        can_peer_reference_candidates_from_coverage(coverage),
        _RULE_IDS,
        _FINDING_MISMATCH,
    )
