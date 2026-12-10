"""Coordinate source-bound validation for mapped and same-voltage power rules."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_power_path_report_sources import (
    RULE_ID,
    power_path_candidates_from_report_source_scan,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_same_voltage_power_input_validation import (
    SameVoltagePowerInputReportValidationInput,
    validate_same_voltage_power_input_findings,
)
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .model_primitives import Digest
from .power_path_report_source_models import PowerPathCandidateReportSourceScan
from .same_voltage_power_input_report_models import SameVoltagePowerInputSplitSource


@dataclass(frozen=True, slots=True)
class PowerPathReportValidationInput:
    """Power-rule source rows and shared report identity for validation."""

    findings: tuple[DesignLintFinding, ...]
    mapped_path_source_scan: PowerPathCandidateReportSourceScan | None
    same_voltage_source_rows: tuple[SameVoltagePowerInputSplitSource, ...] | None
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    report_netlist_sha256: Digest | None
    schema_version: ReportSchemaVersion
    findings_complete: bool


def validate_power_path_report_sources(inputs: PowerPathReportValidationInput) -> None:
    """Validate mapped-path and supply-split projections under shared report context."""
    _validate_mapped_power_path_source(inputs)
    validate_same_voltage_power_input_findings(
        SameVoltagePowerInputReportValidationInput(
            findings=inputs.findings,
            source_rows=inputs.same_voltage_source_rows,
            report_netlist_sha256=inputs.report_netlist_sha256,
            require_source_rows=report_schema_is_at_least(inputs.schema_version, 33),
            findings_complete=inputs.findings_complete,
        )
    )


def _validate_mapped_power_path_source(inputs: PowerPathReportValidationInput) -> None:
    """Bind source rows to the mapped run and replay the complete candidate projection."""
    matching_findings = tuple(item for item in inputs.findings if item.rule_id == RULE_ID)
    rule_runs = tuple(item for item in inputs.mapped_check_runs if item.rule_id == RULE_ID)
    require_source_scan = report_schema_is_at_least(inputs.schema_version, 37)
    if len(rule_runs) > 1:
        raise ValueError("Mapped power-path report must have one execution entry")
    if not rule_runs:
        if inputs.mapped_path_source_scan is not None:
            raise ValueError("Mapped power-path source rows require a matching execution entry")
        if require_source_scan and matching_findings:
            raise ValueError("Design-lint schema v37 requires mapped power-path source rows")
        return

    run = rule_runs[0]
    source_scan = inputs.mapped_path_source_scan
    if run.status == "NOT_CONFIGURED":
        if source_scan is not None:
            raise ValueError("Unconfigured mapped power-path runs cannot carry source rows")
        if require_source_scan and matching_findings:
            raise ValueError("Unconfigured mapped power-path runs cannot carry findings")
        return

    if source_scan is None:
        if require_source_scan:
            raise ValueError("Design-lint schema v37 requires mapped power-path source rows")
        return
    if run.map_sha256 is None or source_scan.map_sha256 != run.map_sha256:
        raise ValueError("Mapped power-path source rows must match the run map digest")
    if source_scan.netlist_sha256 != run.netlist_sha256:
        raise ValueError("Mapped power-path source rows must match the run netlist digest")
    if source_scan.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("Mapped power-path source rows must match the report netlist")
    if source_scan.requirement_count != run.requirement_count:
        raise ValueError("Mapped power-path source scope must match the run requirement count")
    if len(source_scan.candidates) != run.finding_count:
        raise ValueError("Mapped power-path source rows must match the run finding count")
    if inputs.findings_complete:
        validate_report_candidate_projection(
            inputs.findings,
            power_path_candidates_from_report_source_scan(source_scan),
            {RULE_ID},
            "Mapped power-path findings must match retained source rows",
        )
