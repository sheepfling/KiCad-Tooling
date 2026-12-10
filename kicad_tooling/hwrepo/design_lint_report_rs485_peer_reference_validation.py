"""Reconcile RS-485 peer-reference findings with retained source rows."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_rs485_candidates import rs485_peer_reference_candidates_from_coverage
from .design_lint_rule_types import DesignLintRuleId
from .model_primitives import Digest
from .rs485_peer_reference_models import Rs485PeerReferenceCoverageReport

_RULE_ID: DesignLintRuleId = "bus.rs485_peer_reference_review"
_RULE_IDS: frozenset[DesignLintRuleId] = frozenset({_RULE_ID})
_FINDING_MISMATCH = "RS-485 peer-reference findings must match retained source rows"
_SOURCE_REQUIRED = "Design-lint schema v20+ requires RS-485 peer-reference candidate sources"


def validate_rs485_peer_reference_findings(
    coverage: Rs485PeerReferenceCoverageReport | None,
    findings: tuple[DesignLintFinding, ...],
    netlist_sha256: Digest | None,
    *,
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Validate legacy counts or exact RS-485 source-to-finding projections."""
    rs485_findings = tuple(finding for finding in findings if finding.rule_id == _RULE_ID)
    if coverage is None:
        if rs485_findings:
            raise ValueError("RS-485 peer-reference findings require retained coverage")
        return
    if coverage.netlist_sha256 != netlist_sha256:
        raise ValueError("RS-485 peer-reference coverage must use this report's netlist")
    if require_source_rows and coverage.candidate_sources is None:
        raise ValueError(_SOURCE_REQUIRED)
    if not complete:
        return
    if coverage.candidate_sources is None:
        if len(rs485_findings) != coverage.candidate_group_count:
            raise ValueError("RS-485 peer-reference candidate counts must match report findings")
        return
    validate_report_candidate_projection(
        findings,
        rs485_peer_reference_candidates_from_coverage(coverage),
        _RULE_IDS,
        _FINDING_MISMATCH,
    )
