"""Bind saved thermal-pad scope findings to their retained source route."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_pcb_thermal_pad_scope_report_sources import (
    THERMAL_PAD_SCOPE_RULE_ID,
    thermal_pad_scope_candidates_from_report_source,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import (
    PCB_THERMAL_PAD_SCOPE_REPORT_SCHEMA_VERSION,
    ReportSchemaVersion,
    report_schema_is_at_least,
)
from .model_primitives import Digest
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan
from .pcb_thermal_pad_scope_report_source_models import PcbThermalPadScopeReportSourceScan
from .pcb_thermal_via_models import PcbThermalViaCoverageReport


def validate_pcb_thermal_pad_scope_report_sources(
    *,
    findings: tuple[DesignLintFinding, ...],
    source_scan: PcbThermalPadScopeReportSourceScan | None,
    netlist_source_scan: NetlistCandidateReportSourceScan | None,
    thermal_via_coverage: PcbThermalViaCoverageReport,
    report_netlist_sha256: Digest | None,
    report_project_manifest_sha256: Digest | None,
    schema_version: ReportSchemaVersion,
    findings_complete: bool,
) -> None:
    """Require exact prompt replay for schema-66 reports with a retained netlist."""
    rule_findings = tuple(
        finding for finding in findings if finding.rule_id == THERMAL_PAD_SCOPE_RULE_ID
    )
    route_required = report_schema_is_at_least(
        schema_version, int(PCB_THERMAL_PAD_SCOPE_REPORT_SCHEMA_VERSION)
    )
    if source_scan is None:
        if route_required and (rule_findings or (findings_complete and report_netlist_sha256)):
            raise ValueError("Design-lint schema v66 requires thermal-pad scope source rows")
        return
    if not route_required:
        raise ValueError("Thermal-pad scope source rows require report schema version 66")
    if netlist_source_scan is None:
        raise ValueError("Thermal-pad scope source rows require the shared netlist source scan")
    if netlist_source_scan.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Thermal-pad scope source rows must match this report's netlist")
    if source_scan.project_manifest_sha256 != report_project_manifest_sha256:
        raise ValueError("Thermal-pad scope project kind must match report manifest identity")
    if source_scan.thermal_via_map_sha256 != thermal_via_coverage.map_sha256:
        raise ValueError("Thermal-pad scope source map must match thermal-via coverage identity")
    if not findings_complete:
        return
    validate_report_candidate_projection(
        findings,
        thermal_pad_scope_candidates_from_report_source(netlist_source_scan, source_scan),
        {THERMAL_PAD_SCOPE_RULE_ID},
        "Thermal-pad scope findings must match retained project and netlist sources",
    )
