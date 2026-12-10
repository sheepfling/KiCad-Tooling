"""Replay saved switching-loop findings from retained typed coverage."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_pcb_requirement_candidates import pcb_requirement_coverage_candidates
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport

_RULE_IDS = frozenset({"pcb.switching_loop_geometry"})
_FINDING_MISMATCH = "PCB switching-loop findings must match retained coverage entries"


def validate_pcb_switching_loop_findings(
    *,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    schema_version: ReportSchemaVersion,
    pcb_switching_loop: PcbSwitchingLoopCoverageReport,
) -> None:
    """Require schema-60 reports to preserve the live switching-loop projection."""
    if not complete or not report_schema_is_at_least(schema_version, 60):
        return
    candidates = pcb_requirement_coverage_candidates(
        pcb_switching_loop_coverage=pcb_switching_loop
    )
    validate_report_candidate_projection(
        findings,
        candidates,
        _RULE_IDS,
        _FINDING_MISMATCH,
    )
