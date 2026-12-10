"""Reconcile USB peer-reference findings with retained candidate sources."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_usb_peer_candidate_report import usb_peer_reference_candidates_from_coverage
from .model_primitives import Digest
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport

_RULE_ID: DesignLintRuleId = "bus.usb_peer_reference_review"
_RULE_IDS: frozenset[DesignLintRuleId] = frozenset({_RULE_ID})
_FINDING_MISMATCH = "USB peer-reference findings must match retained source rows"
_SOURCE_REQUIRED = "Design-lint schema v22+ requires USB peer-reference candidate sources"


def validate_usb_peer_reference_findings(
    coverage: UsbPeerReferenceCoverageReport | None,
    findings: tuple[DesignLintFinding, ...],
    netlist_sha256: Digest | None,
    *,
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Validate legacy candidate counts or exact USB source-to-finding projections."""
    usb_findings = tuple(finding for finding in findings if finding.rule_id == _RULE_ID)
    if coverage is None:
        if require_source_rows and usb_findings:
            raise ValueError(_SOURCE_REQUIRED)
        return
    if coverage.netlist_sha256 != netlist_sha256:
        raise ValueError("USB peer-reference coverage must use this report's netlist")
    if require_source_rows and coverage.candidate_sources is None:
        raise ValueError(_SOURCE_REQUIRED)
    if not complete:
        return
    if coverage.candidate_sources is None:
        if len(usb_findings) != coverage.candidate_group_count:
            raise ValueError("USB peer-reference candidate counts must match report findings")
        return
    validate_report_candidate_projection(
        findings,
        usb_peer_reference_candidates_from_coverage(coverage),
        _RULE_IDS,
        _FINDING_MISMATCH,
    )
