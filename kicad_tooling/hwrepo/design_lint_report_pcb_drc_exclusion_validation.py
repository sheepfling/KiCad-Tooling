"""Replay schema-65 per-violation PCB DRC exclusion findings."""

from __future__ import annotations

from collections.abc import Mapping

from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import (
    PCB_DRC_EXCLUSION_REPORT_SCHEMA_VERSION,
    ReportSchemaVersion,
    ReportStatus,
    report_schema_is_at_least,
)
from .model_primitives import Digest, RepositoryPath
from .pcb_drc_exclusion_report_source_models import PcbDrcExclusionReportSourceScan
from .pcb_drc_exclusion_report_source_service import (
    PCB_DRC_EXCLUSION_REPORT_SOURCE_RULE_IDS,
)
from .pcb_drc_exclusion_review import pcb_drc_exclusion_candidates_from_report_source

_FAILED_CAPTURE_STATES = frozenset(
    {
        "MISSING_FROM_SOURCE_INVENTORY",
        "SOURCE_CHANGED",
        "INVALID_PATH",
        "MALFORMED",
    }
)


def validate_pcb_drc_exclusion_report_sources(
    *,
    findings: tuple[DesignLintFinding, ...],
    source_scan: PcbDrcExclusionReportSourceScan | None,
    source_hashes: Mapping[RepositoryPath, Digest],
    report_status: ReportStatus,
    schema_version: ReportSchemaVersion,
    findings_complete: bool,
) -> None:
    """Bind complete schema-65 DRC exclusion findings to retained settings."""
    rule_findings = tuple(
        finding
        for finding in findings
        if finding.rule_id in PCB_DRC_EXCLUSION_REPORT_SOURCE_RULE_IDS
    )
    route_required = report_schema_is_at_least(
        schema_version, int(PCB_DRC_EXCLUSION_REPORT_SCHEMA_VERSION)
    )
    if source_scan is None:
        if route_required and (findings_complete or rule_findings):
            raise ValueError("Design-lint schema v65 requires a PCB DRC exclusion source scan")
        return
    if not route_required:
        raise ValueError("PCB DRC exclusion source rows require report schema version 65")

    _validate_source_inventory_binding(source_scan, source_hashes)
    if not findings_complete:
        return
    if source_scan.state in _FAILED_CAPTURE_STATES:
        if report_status != "BLOCKED":
            raise ValueError("Failed PCB DRC exclusion capture requires a blocked report")
        candidates = ()
    else:
        candidates = pcb_drc_exclusion_candidates_from_report_source(source_scan)
    validate_report_candidate_projection(
        findings,
        candidates,
        PCB_DRC_EXCLUSION_REPORT_SOURCE_RULE_IDS,
        "PCB DRC exclusion findings must match the retained project-settings scan",
    )


def _validate_source_inventory_binding(
    source_scan: PcbDrcExclusionReportSourceScan,
    source_hashes: Mapping[RepositoryPath, Digest],
) -> None:
    """Require a captured or failed source to agree with report source hashes."""
    if source_scan.state in {"OUT_OF_SCOPE_PROJECT_KIND", "UNSUPPORTED_KICAD_VERSION"}:
        return
    recorded_sha256 = source_hashes.get(source_scan.project_path)
    if source_scan.source_sha256 is not None:
        if recorded_sha256 != source_scan.source_sha256:
            raise ValueError("PCB DRC exclusion source digest must match report source hashes")
        return
    if recorded_sha256 is not None:
        raise ValueError("Unbound PCB DRC exclusion settings cannot appear in report source hashes")
