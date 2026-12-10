"""Reconcile I2C peer-reference findings with retained source rows."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_i2c_candidates import i2c_peer_reference_candidates_from_coverage
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_rule_types import DesignLintRuleId
from .i2c_peer_reference_models import I2cPeerReferenceCoverageReport
from .model_primitives import Digest

_RULE_ID: DesignLintRuleId = "bus.i2c_peer_reference_review"
_RULE_IDS: frozenset[DesignLintRuleId] = frozenset({_RULE_ID})
_FINDING_MISMATCH = "I2C peer-reference findings must match retained source rows"
_SOURCE_REQUIRED = "Design-lint schema v21+ requires I2C peer-reference candidate sources"


def validate_i2c_peer_reference_findings(
    coverage: I2cPeerReferenceCoverageReport | None,
    findings: tuple[DesignLintFinding, ...],
    netlist_sha256: Digest | None,
    *,
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Validate legacy counts or exact I2C source-to-finding projections."""
    i2c_findings = tuple(finding for finding in findings if finding.rule_id == _RULE_ID)
    if coverage is None:
        if require_source_rows and i2c_findings:
            raise ValueError(_SOURCE_REQUIRED)
        return
    if coverage.netlist_sha256 != netlist_sha256:
        raise ValueError("I2C peer-reference coverage must use this report's netlist")
    if require_source_rows and coverage.candidate_sources is None:
        raise ValueError(_SOURCE_REQUIRED)
    if not complete:
        return
    if coverage.candidate_sources is None:
        if len(i2c_findings) != coverage.candidate_group_count:
            raise ValueError("I2C peer-reference candidate counts must match report findings")
        return
    validate_report_candidate_projection(
        findings,
        i2c_peer_reference_candidates_from_coverage(coverage),
        _RULE_IDS,
        _FINDING_MISMATCH,
    )
