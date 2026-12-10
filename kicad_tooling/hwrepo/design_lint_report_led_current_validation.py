"""Validate saved mapped LED current findings against their retained source route."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_led_current_report_sources import (
    RULE_ID,
    led_current_range_candidates_from_report_source_scan,
)
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .led_current_range_report_source_models import LedCurrentRangeCandidateReportSourceScan
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class LedCurrentReportValidationInput:
    """Findings, mapped execution and retained source for one LED current rule."""

    findings: tuple[DesignLintFinding, ...]
    source_scan: LedCurrentRangeCandidateReportSourceScan | None
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    report_netlist_sha256: Digest | None
    schema_version: ReportSchemaVersion
    findings_complete: bool


def validate_led_current_report_sources(inputs: LedCurrentReportValidationInput) -> None:
    """Bind source identity, execution scope and finding projection for mapped LEDs."""
    findings = tuple(item for item in inputs.findings if item.rule_id == RULE_ID)
    runs = tuple(item for item in inputs.mapped_check_runs if item.rule_id == RULE_ID)
    require_source_scan = report_schema_is_at_least(inputs.schema_version, 53) and (
        inputs.findings_complete
    )
    if len(runs) > 1:
        raise ValueError("Mapped LED current reports must have one rule execution entry")
    if not runs:
        if inputs.source_scan is not None:
            raise ValueError("LED current source rows require a matching execution entry")
        if require_source_scan:
            raise ValueError("Design-lint schema v53 requires an LED current execution entry")
        if findings:
            raise ValueError("LED current findings require a matching execution entry")
        return

    run = runs[0]
    source_scan = inputs.source_scan
    if run.status == "NOT_CONFIGURED":
        if source_scan is not None:
            raise ValueError("Unconfigured LED current rules cannot carry source rows")
        if findings:
            raise ValueError("Unconfigured LED current rules cannot carry findings")
        return

    if source_scan is None:
        if require_source_scan:
            raise ValueError("Design-lint schema v53 requires LED current source rows")
        return
    if source_scan.map_sha256 != run.map_sha256:
        raise ValueError("LED current source rows must match the run map digest")
    if source_scan.netlist_sha256 != run.netlist_sha256:
        raise ValueError("LED current source rows must match the run netlist digest")
    if source_scan.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("LED current source rows must match the report netlist")
    if source_scan.requirement_count != run.requirement_count:
        raise ValueError("LED current source scope must match authored requirements")

    candidates = led_current_range_candidates_from_report_source_scan(source_scan)
    if len(candidates) != run.finding_count:
        raise ValueError("LED current source replay must match the run finding count")
    if inputs.findings_complete:
        validate_report_candidate_projection(
            inputs.findings,
            candidates,
            {RULE_ID},
            "LED current findings must match retained source rows",
        )
