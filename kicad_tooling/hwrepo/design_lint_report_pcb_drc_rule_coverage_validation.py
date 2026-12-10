"""Replay saved PCB DRC requirement findings from retained typed reports."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_pcb_requirement_candidates import pcb_requirement_coverage_candidates
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_pcb_drc_rule_coverage_evidence import PcbDrcRuleCoverageEvidence
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least

_RULE_IDS = frozenset(
    {
        "pcb.differential_pair_rule_coverage",
        "pcb.signal_path_rule_coverage",
    }
)
_FINDING_MISMATCH = "PCB DRC requirement findings must match retained coverage entries"


def validate_pcb_drc_rule_coverage_findings(
    *,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    schema_version: ReportSchemaVersion,
    coverage: PcbDrcRuleCoverageEvidence,
) -> None:
    """Require schema-60 reports to preserve pair and signal-path projections."""
    if not complete or not report_schema_is_at_least(schema_version, 60):
        return
    candidates = pcb_requirement_coverage_candidates(
        pcb_differential_pair_coverage=coverage.differential_pair,
        pcb_signal_path_coverage=coverage.signal_path,
    )
    validate_report_candidate_projection(
        findings,
        candidates,
        _RULE_IDS,
        _FINDING_MISMATCH,
    )
