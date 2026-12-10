"""Replay schema-64 custom PCB DRC rule findings from retained source facts."""

from __future__ import annotations

from collections.abc import Mapping

from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import (
    PCB_DRU_RULE_REPORT_SCHEMA_VERSION,
    ReportSchemaVersion,
    ReportStatus,
    report_schema_is_at_least,
)
from .model_primitives import Digest, RepositoryPath
from .pcb_dru_rule_report_source_models import PcbDruRuleReportSourceScan
from .pcb_dru_rule_report_source_service import (
    PCB_DRU_RULE_REPORT_SOURCE_RULE_IDS,
    pcb_dru_rule_candidates_from_report_source,
)

_FAILED_CAPTURE_STATES = frozenset(
    {
        "MISSING_FROM_SOURCE_INVENTORY",
        "SOURCE_CHANGED",
        "INVALID_PATH",
        "MALFORMED",
    }
)


def validate_pcb_dru_rule_report_sources(
    *,
    findings: tuple[DesignLintFinding, ...],
    source_scan: PcbDruRuleReportSourceScan | None,
    source_hashes: Mapping[RepositoryPath, Digest],
    report_status: ReportStatus,
    schema_version: ReportSchemaVersion,
    findings_complete: bool,
) -> None:
    """Bind schema-64 custom DRC findings to the exact retained `.kicad_dru` scan."""
    route_required = report_schema_is_at_least(
        schema_version, int(PCB_DRU_RULE_REPORT_SCHEMA_VERSION)
    )
    if source_scan is None:
        if route_required:
            raise ValueError("Design-lint schema v64 requires a custom PCB DRC source scan")
        return
    if not route_required:
        raise ValueError("Custom PCB DRC source rows require report schema version 64")

    _validate_source_inventory_binding(source_scan, source_hashes)
    if not findings_complete:
        return
    if source_scan.state in _FAILED_CAPTURE_STATES:
        if report_status != "BLOCKED":
            raise ValueError("Failed custom PCB DRC source capture requires a blocked report")
        candidates = ()
    else:
        candidates = pcb_dru_rule_candidates_from_report_source(source_scan)
    validate_report_candidate_projection(
        findings,
        candidates,
        PCB_DRU_RULE_REPORT_SOURCE_RULE_IDS,
        "Custom PCB DRC findings must match the retained rule source scan",
    )


def _validate_source_inventory_binding(
    source_scan: PcbDruRuleReportSourceScan,
    source_hashes: Mapping[RepositoryPath, Digest],
) -> None:
    _validate_optional_source(
        source_scan.rule_source_path,
        source_scan.rule_source_sha256,
        source_hashes,
        "Custom PCB DRC rule source",
    )
    for source in (source_scan.project_source, source_scan.board_source):
        if source is not None:
            _validate_optional_source(
                source.source_path,
                source.source_sha256,
                source_hashes,
                "Custom PCB DRC paired source",
            )
    if source_scan.failure_source_path is not None:
        _validate_optional_source(
            source_scan.failure_source_path,
            source_scan.failure_source_sha256,
            source_hashes,
            "Failed custom PCB DRC companion source",
        )


def _validate_optional_source(
    path: RepositoryPath,
    expected_sha256: Digest | None,
    source_hashes: Mapping[RepositoryPath, Digest],
    label: str,
) -> None:
    recorded_sha256 = source_hashes.get(path)
    if expected_sha256 is None:
        if recorded_sha256 is not None:
            raise ValueError(f"Unbound {label} cannot appear in report source hashes")
    elif recorded_sha256 != expected_sha256:
        raise ValueError(f"{label} digest must match report source hashes")
