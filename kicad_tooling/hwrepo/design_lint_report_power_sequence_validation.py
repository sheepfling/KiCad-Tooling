"""Validate saved mapped power-sequence findings against retained source rows."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_power_sequence_report_sources import (
    RULE_ID,
    power_sequence_candidates_from_report_source_scan,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .model_primitives import Digest
from .power_sequence_report_source_models import PowerSequenceCandidateReportSourceScan


@dataclass(frozen=True, slots=True)
class PowerSequenceReportValidationInput:
    """Source rows and report context needed to replay one power-sequence rule."""

    findings: tuple[DesignLintFinding, ...]
    source_scan: PowerSequenceCandidateReportSourceScan | None
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    report_netlist_sha256: Digest | None
    schema_version: ReportSchemaVersion
    findings_complete: bool


def validate_power_sequence_report_sources(inputs: PowerSequenceReportValidationInput) -> None:
    """Bind the authored sequence map and replay its complete finding projection."""
    findings = tuple(item for item in inputs.findings if item.rule_id == RULE_ID)
    runs = tuple(item for item in inputs.mapped_check_runs if item.rule_id == RULE_ID)
    require_source_scan = report_schema_is_at_least(inputs.schema_version, 40) and (
        inputs.findings_complete
    )
    if len(runs) > 1:
        raise ValueError("Mapped power-sequence reports must have one rule execution entry")
    if not runs:
        if inputs.source_scan is not None:
            raise ValueError("Power-sequence source rows require a matching execution entry")
        if require_source_scan:
            raise ValueError("Design-lint schema v40 requires a power-sequence execution entry")
        if findings:
            raise ValueError("Power-sequence findings require a matching execution entry")
        return

    run = runs[0]
    source_scan = inputs.source_scan
    if run.status == "NOT_CONFIGURED":
        if source_scan is not None:
            raise ValueError("Unconfigured power-sequence rules cannot carry source rows")
        if findings:
            raise ValueError("Unconfigured power-sequence rules cannot carry findings")
        return

    if source_scan is None:
        if require_source_scan:
            raise ValueError("Design-lint schema v40 requires power-sequence source rows")
        return
    if run.map_sha256 is None or source_scan.map_sha256 != run.map_sha256:
        raise ValueError("Power-sequence source rows must match the run map digest")
    if source_scan.netlist_sha256 != run.netlist_sha256:
        raise ValueError("Power-sequence source rows must match the run netlist digest")
    if source_scan.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("Power-sequence source rows must match the report netlist")
    if source_scan.requirement_count != run.requirement_count:
        raise ValueError("Power-sequence source scope must match authored requirements")
    if len(source_scan.candidates) != run.finding_count:
        raise ValueError("Power-sequence source rows must match the run finding count")
    if inputs.findings_complete:
        validate_report_candidate_projection(
            inputs.findings,
            power_sequence_candidates_from_report_source_scan(source_scan),
            {RULE_ID},
            "Power-sequence findings must match retained source rows",
        )
