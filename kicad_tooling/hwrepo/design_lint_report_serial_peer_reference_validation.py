"""Reconcile serial peer-reference findings with retained source rows."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_serial_peer_candidates import serial_reference_candidates_from_coverage
from .model_primitives import Digest
from .serial_peer_reference_models import SerialPeerReferenceCoverageReport

_RULE_ID: DesignLintRuleId = "bus.serial_peer_reference_review"
_RULE_IDS: frozenset[DesignLintRuleId] = frozenset({_RULE_ID})
_FINDING_MISMATCH = "Serial peer-reference findings must match retained source rows"
_SOURCE_REQUIRED = "Design-lint schema v18+ requires serial peer-reference candidate sources"


def validate_serial_peer_reference_findings(
    coverage: SerialPeerReferenceCoverageReport | None,
    findings: tuple[DesignLintFinding, ...],
    netlist_sha256: Digest | None,
    *,
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Validate legacy counts or exact serial source-to-finding projections."""
    serial_findings = tuple(finding for finding in findings if finding.rule_id == _RULE_ID)
    if coverage is None:
        if require_source_rows and serial_findings:
            raise ValueError(_SOURCE_REQUIRED)
        return
    if coverage.netlist_sha256 != netlist_sha256:
        raise ValueError("Serial peer-reference coverage must use this report's netlist")
    if require_source_rows and coverage.candidate_sources is None:
        raise ValueError(_SOURCE_REQUIRED)
    if not complete:
        return
    if coverage.candidate_sources is None:
        if len(serial_findings) != coverage.candidate_group_count:
            raise ValueError("Serial peer-reference candidate counts must match report findings")
        return
    candidates = serial_reference_candidates_from_coverage(coverage)
    validate_report_candidate_projection(
        findings,
        candidates,
        _RULE_IDS,
        _FINDING_MISMATCH,
    )
