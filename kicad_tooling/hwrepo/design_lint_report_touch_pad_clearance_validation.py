"""Rebuild touch-pad clearance findings from retained report source rows."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_pcb_touch_pad_clearance_candidate_evidence import (
    touch_pad_clearance_violations,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport


@dataclass(frozen=True, slots=True)
class TouchPadClearanceReportValidationInput:
    """One retained source report and the completeness of its finding collection."""

    coverage: PcbTouchPadClearanceCoverageReport
    findings: tuple[DesignLintFinding, ...]
    complete: bool


def validate_touch_pad_clearance_findings(
    inputs: TouchPadClearanceReportValidationInput,
) -> None:
    """Require current touch-pad reports to reproduce exact candidate findings."""
    if not inputs.complete or inputs.coverage.status not in {
        "COMPLETE",
        "INCOMPLETE",
        "BLOCKED",
    }:
        return
    validate_report_candidate_projection(
        inputs.findings,
        touch_pad_clearance_violations(inputs.coverage),
        {"pcb.touch_pad_reference_clearance"},
        "Touch-pad clearance findings must match source-bound coverage rows",
    )
