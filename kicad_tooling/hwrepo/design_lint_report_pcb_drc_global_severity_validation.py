"""Replay global PCB DRC severity findings from retained project settings."""

from __future__ import annotations

from collections.abc import Mapping

from .design_lint_finding_models import DesignLintFinding
from .design_lint_pcb_drc_global_severity_candidate_evidence import PcbDrcSeverityCandidate
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import (
    PCB_DRC_GLOBAL_SEVERITY_REPORT_SCHEMA_VERSION,
    ReportSchemaVersion,
    ReportStatus,
    report_schema_is_at_least,
)
from .model_primitives import Digest, RepositoryPath
from .pcb_drc_global_severity_candidates import (
    PCB_DRC_GLOBAL_SEVERITY_RULE_IDS,
    pcb_drc_global_severity_candidates_from_report_source,
)
from .pcb_drc_global_severity_report_source_models import (
    PcbDrcGlobalSeverityReportSourceScan,
)


def validate_pcb_drc_global_severity_report_sources(
    *,
    findings: tuple[DesignLintFinding, ...],
    source_scan: PcbDrcGlobalSeverityReportSourceScan | None,
    source_hashes: Mapping[RepositoryPath, Digest],
    report_status: ReportStatus,
    schema_version: ReportSchemaVersion,
    findings_complete: bool,
) -> None:
    """Bind schema-63 severity projections to the retained `.kicad_pro` capture."""
    rule_findings = tuple(
        finding for finding in findings if finding.rule_id in PCB_DRC_GLOBAL_SEVERITY_RULE_IDS
    )
    route_required = report_schema_is_at_least(
        schema_version, int(PCB_DRC_GLOBAL_SEVERITY_REPORT_SCHEMA_VERSION)
    )
    if source_scan is None:
        if route_required and (findings_complete or rule_findings):
            raise ValueError(
                "Design-lint schema v63 requires a global PCB DRC settings source scan"
            )
        return
    if not route_required:
        raise ValueError("Global PCB DRC settings source rows require report schema version 63")

    _validate_source_inventory_binding(source_scan, source_hashes)
    if not findings_complete:
        return

    if source_scan.state in {
        "MISSING_FROM_SOURCE_INVENTORY",
        "SOURCE_CHANGED",
        "INVALID_PATH",
        "MALFORMED",
    }:
        if report_status != "BLOCKED":
            raise ValueError("Failed global PCB DRC source capture requires a blocked report")
        candidates: tuple[PcbDrcSeverityCandidate, ...] = ()
    else:
        candidates = pcb_drc_global_severity_candidates_from_report_source(source_scan)
    validate_report_candidate_projection(
        findings,
        candidates,
        PCB_DRC_GLOBAL_SEVERITY_RULE_IDS,
        "Global PCB DRC findings must match the retained settings source scan",
    )


def _validate_source_inventory_binding(
    source_scan: PcbDrcGlobalSeverityReportSourceScan,
    source_hashes: Mapping[RepositoryPath, Digest],
) -> None:
    """Ensure the retained scan refers to the report's exact source inventory."""
    if source_scan.state in {"OUT_OF_SCOPE_PROJECT_KIND", "UNSUPPORTED_KICAD_VERSION"}:
        return
    recorded_sha256 = source_hashes.get(source_scan.project_path)
    if source_scan.source_sha256 is not None:
        if recorded_sha256 != source_scan.source_sha256:
            raise ValueError("Global PCB DRC source digest must match report source hashes")
        return
    if recorded_sha256 is not None:
        raise ValueError("Unbound global PCB DRC settings cannot appear in report source hashes")
