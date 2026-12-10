"""Validate saved mapped oscillator findings against retained source rows."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_oscillator_output_path_report_sources import (
    RULE_ID,
    oscillator_output_path_candidates_from_report_source_scan,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .model_primitives import Digest
from .oscillator_output_path_report_source_models import (
    OscillatorOutputPathCandidateReportSourceScan,
)


@dataclass(frozen=True, slots=True)
class OscillatorOutputPathReportValidationInput:
    """Report findings, map execution, and retained oscillator source rows."""

    findings: tuple[DesignLintFinding, ...]
    source_scan: OscillatorOutputPathCandidateReportSourceScan | None
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    report_netlist_sha256: Digest | None
    schema_version: ReportSchemaVersion
    findings_complete: bool


def validate_oscillator_output_path_report_sources(
    inputs: OscillatorOutputPathReportValidationInput,
) -> None:
    """Bind the authored oscillator map and replay its full finding projection."""
    findings = tuple(item for item in inputs.findings if item.rule_id == RULE_ID)
    runs = tuple(item for item in inputs.mapped_check_runs if item.rule_id == RULE_ID)
    require_source_scan = report_schema_is_at_least(inputs.schema_version, 52) and (
        inputs.findings_complete
    )
    if len(runs) > 1:
        raise ValueError("Mapped oscillator reports must have one rule execution entry")
    if not runs:
        if inputs.source_scan is not None:
            raise ValueError("Oscillator source rows require a matching execution entry")
        if require_source_scan:
            raise ValueError("Design-lint schema v52 requires an oscillator execution entry")
        if findings:
            raise ValueError("Oscillator findings require a matching execution entry")
        return

    run = runs[0]
    source_scan = inputs.source_scan
    if run.status == "NOT_CONFIGURED":
        if source_scan is not None:
            raise ValueError("Unconfigured oscillator rules cannot carry source rows")
        if findings:
            raise ValueError("Unconfigured oscillator rules cannot carry findings")
        return

    if source_scan is None:
        if require_source_scan:
            raise ValueError("Design-lint schema v52 requires oscillator source rows")
        return
    if run.map_sha256 is None or source_scan.map_sha256 != run.map_sha256:
        raise ValueError("Oscillator source rows must match the run map digest")
    if source_scan.netlist_sha256 != run.netlist_sha256:
        raise ValueError("Oscillator source rows must match the run netlist digest")
    if source_scan.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("Oscillator source rows must match the report netlist")
    if source_scan.requirement_count != run.requirement_count:
        raise ValueError("Oscillator source scope must match authored requirements")
    if len(source_scan.candidates) != run.finding_count:
        raise ValueError("Oscillator source rows must match the run finding count")
    if inputs.findings_complete:
        validate_report_candidate_projection(
            inputs.findings,
            oscillator_output_path_candidates_from_report_source_scan(source_scan),
            {RULE_ID},
            "Oscillator findings must match retained source rows",
        )
