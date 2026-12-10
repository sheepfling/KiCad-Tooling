"""Reconcile mapped USB data-path findings with their retained source route."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .design_lint_usb_data_path_report_sources import (
    RULE_ID,
    usb_data_path_candidates_from_report_source_scan,
)
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class UsbDataPathReportValidationInput:
    """Findings, mapped execution, and report identity for one USB rule."""

    findings: tuple[DesignLintFinding, ...]
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    report_netlist_sha256: Digest | None
    schema_version: ReportSchemaVersion
    findings_complete: bool


def validate_usb_data_path_report_sources(inputs: UsbDataPathReportValidationInput) -> None:
    """Bind the authored USB map, observed netlist, and complete finding projection."""
    findings = tuple(item for item in inputs.findings if item.rule_id == RULE_ID)
    runs = tuple(item for item in inputs.mapped_check_runs if item.rule_id == RULE_ID)
    require_source_scan = report_schema_is_at_least(inputs.schema_version, 54)
    if len(runs) > 1:
        raise ValueError("Mapped USB data-path reports must have one rule execution entry")
    if not runs:
        if findings:
            raise ValueError("USB data-path findings require a matching execution entry")
        return

    run = runs[0]
    source_scan = run.usb_data_path_candidate_source_scan
    if run.status == "NOT_CONFIGURED":
        if source_scan is not None:
            raise ValueError("Unconfigured USB data-path rules cannot carry source rows")
        if findings:
            raise ValueError("Unconfigured USB data-path rules cannot carry findings")
        return
    if source_scan is None:
        if require_source_scan:
            raise ValueError("Design-lint schema v54 requires USB data-path source rows")
        return
    if source_scan.map_sha256 != run.map_sha256:
        raise ValueError("USB data-path source rows must match the run map digest")
    if source_scan.netlist_sha256 != run.netlist_sha256:
        raise ValueError("USB data-path source rows must match the run netlist digest")
    if source_scan.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("USB data-path source rows must match the report netlist")
    if source_scan.requirement_count != run.requirement_count:
        raise ValueError("USB data-path source scope must match authored requirements")

    candidates = usb_data_path_candidates_from_report_source_scan(source_scan)
    if len(candidates) != run.finding_count:
        raise ValueError("USB data-path source replay must match the run finding count")
    if inputs.findings_complete:
        validate_report_candidate_projection(
            inputs.findings,
            candidates,
            {RULE_ID},
            "USB data-path findings must match retained source rows",
        )
