"""Replay saved RF antenna findings from retained coverage entries."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_pcb_requirement_candidates import pcb_requirement_coverage_candidates
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import (
    ReportSchemaVersion,
    report_schema_is_at_least,
)
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport

_RULE_IDS = frozenset({"pcb.rf_module_antenna_keepout_coverage"})
_FINDING_MISMATCH = "RF module antenna findings must match source-bound coverage entries"


@dataclass(frozen=True, slots=True)
class PcbRfAntennaReportValidationInput:
    """One retained RF coverage report and its finding-collection boundary."""

    coverage: PcbRfModuleAntennaCoverageReport
    findings: tuple[DesignLintFinding, ...]
    complete: bool
    schema_version: ReportSchemaVersion


def validate_pcb_rf_antenna_findings(inputs: PcbRfAntennaReportValidationInput) -> None:
    """Replay exact RF candidate projections in reports using schema 45 or later."""
    if not inputs.complete or not report_schema_is_at_least(inputs.schema_version, 45):
        return
    validate_report_candidate_projection(
        inputs.findings,
        pcb_requirement_coverage_candidates(
            pcb_rf_module_antenna_coverage=inputs.coverage,
        ),
        _RULE_IDS,
        _FINDING_MISMATCH,
    )
