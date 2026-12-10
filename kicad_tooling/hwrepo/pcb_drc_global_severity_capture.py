"""Capture exact, category-specific global PCB DRC severity settings."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TypedDict

from .contracts import repo_path
from .design_lint_pcb_drc_global_severity_candidate_evidence import (
    WARNING_DEFAULT_DRC_SUPPORTED_VERSIONS,
)
from .evidence import digest
from .model_primitives import Digest, RepositoryPath
from .pcb_drc_global_severity_report_source_models import (
    PcbDrcGlobalSeverityFailureCode,
    PcbDrcGlobalSeverityReportSourceScan,
    PcbDrcGlobalSeverityScanState,
)
from .pcb_drc_project_settings import (
    PcbDrcCheckSeverity,
    configured_core_drc_check_severities,
    configured_dfm_drc_check_severities,
    configured_electrical_drc_check_severities,
    configured_miscellaneous_drc_check_severities,
    configured_signal_integrity_drc_check_severities,
    configured_warning_default_drc_check_severities,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


class _CaptureIdentity(TypedDict):
    project_path: RepositoryPath
    project_kind: ProjectKind
    kicad_version: str


class _SeverityCategoryRecords(TypedDict):
    core_severities: tuple[PcbDrcCheckSeverity, ...] | None
    dfm_severities: tuple[PcbDrcCheckSeverity, ...] | None
    warning_default_severities: tuple[PcbDrcCheckSeverity, ...] | None
    signal_integrity_severities: tuple[PcbDrcCheckSeverity, ...] | None
    electrical_severities: tuple[PcbDrcCheckSeverity, ...] | None
    miscellaneous_severities: tuple[PcbDrcCheckSeverity, ...] | None


def capture_pcb_drc_global_severity_source_scan(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> PcbDrcGlobalSeverityReportSourceScan:
    """Retain source identity and all supported severity categories in one read."""
    project_path = config.project
    common: _CaptureIdentity = {
        "project_path": project_path,
        "project_kind": config.kind,
        "kicad_version": config.kicad_version,
    }
    if config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return PcbDrcGlobalSeverityReportSourceScan(
            state="OUT_OF_SCOPE_PROJECT_KIND",
            **common,
        )
    if not config.kicad_version.startswith("10."):
        return PcbDrcGlobalSeverityReportSourceScan(
            state="UNSUPPORTED_KICAD_VERSION",
            **common,
        )

    root = root.resolve()
    expected_sha256 = source_hashes.get(project_path)
    try:
        settings_file = repo_path(root, project_path)
    except ValueError as exc:
        return _failure(
            "INVALID_PATH",
            "invalid_repository_path",
            f"{project_path}: project settings path is not repository-relative: {exc}",
            common=common,
            source_sha256=expected_sha256,
        )

    if not settings_file.exists():
        if expected_sha256 is None:
            return PcbDrcGlobalSeverityReportSourceScan(state="ABSENT", **common)
        return _failure(
            "SOURCE_CHANGED",
            "source_changed",
            "Source-bound KiCad project settings disappeared during inspection",
            common=common,
            source_sha256=expected_sha256,
        )
    if not settings_file.is_file():
        return _failure(
            "INVALID_PATH",
            "not_regular_file",
            "KiCad project settings path is not a regular file",
            common=common,
            source_sha256=expected_sha256,
        )

    try:
        raw_document = settings_file.read_bytes()
    except OSError as exc:
        return _failure(
            "MALFORMED",
            "read_failed",
            f"{project_path}: could not read KiCad project settings: {exc}",
            common=common,
            source_sha256=expected_sha256,
        )
    observed_sha256 = hashlib.sha256(raw_document).hexdigest()
    if expected_sha256 is None:
        return _failure(
            "MISSING_FROM_SOURCE_INVENTORY",
            "missing_from_source_inventory",
            "KiCad project settings are outside source-bound project inputs",
            common=common,
            observed_sha256=observed_sha256,
        )
    if observed_sha256 != expected_sha256:
        return _failure(
            "SOURCE_CHANGED",
            "source_changed",
            "KiCad project settings differ from source-bound project inputs",
            common=common,
            source_sha256=expected_sha256,
            observed_sha256=observed_sha256,
        )

    try:
        document = raw_document.decode("utf-8")
    except UnicodeError as exc:
        return _failure(
            "MALFORMED",
            "decode_failed",
            f"{project_path}: KiCad project settings are not UTF-8: {exc}",
            common=common,
            source_sha256=expected_sha256,
            observed_sha256=observed_sha256,
        )

    try:
        categories = _parse_supported_categories(document, config.kicad_version)
    except (TypeError, ValueError) as exc:
        return _failure(
            "MALFORMED",
            "malformed_settings",
            f"{project_path}: could not parse supported PCB DRC severity settings: {exc}",
            common=common,
            source_sha256=expected_sha256,
            observed_sha256=observed_sha256,
        )

    try:
        final_sha256 = digest(settings_file)
    except OSError as exc:
        return _failure(
            "SOURCE_CHANGED",
            "source_changed",
            f"{project_path}: settings source became unavailable during capture: {exc}",
            common=common,
            source_sha256=expected_sha256,
            observed_sha256=observed_sha256,
        )
    if final_sha256 != expected_sha256:
        return _failure(
            "SOURCE_CHANGED",
            "source_changed",
            "KiCad project settings changed during design-lint inspection",
            common=common,
            source_sha256=expected_sha256,
            observed_sha256=final_sha256,
        )
    return PcbDrcGlobalSeverityReportSourceScan(
        state="SOURCE_BOUND",
        **common,
        source_sha256=expected_sha256,
        observed_sha256=final_sha256,
        **categories,
    )


def _parse_supported_categories(
    document: str,
    kicad_version: str,
) -> _SeverityCategoryRecords:
    categories: _SeverityCategoryRecords = {
        "core_severities": configured_core_drc_check_severities(document),
        "dfm_severities": None,
        "warning_default_severities": None,
        "signal_integrity_severities": None,
        "electrical_severities": None,
        "miscellaneous_severities": None,
    }
    if kicad_version.startswith("10.0."):
        categories.update(
            dfm_severities=configured_dfm_drc_check_severities(document),
            signal_integrity_severities=configured_signal_integrity_drc_check_severities(document),
            electrical_severities=configured_electrical_drc_check_severities(document),
            miscellaneous_severities=configured_miscellaneous_drc_check_severities(document),
        )
    if kicad_version in WARNING_DEFAULT_DRC_SUPPORTED_VERSIONS:
        categories["warning_default_severities"] = configured_warning_default_drc_check_severities(
            document
        )
    return categories


def _failure(
    state: PcbDrcGlobalSeverityScanState,
    failure_code: PcbDrcGlobalSeverityFailureCode,
    detail: str,
    *,
    common: _CaptureIdentity,
    source_sha256: Digest | None = None,
    observed_sha256: Digest | None = None,
) -> PcbDrcGlobalSeverityReportSourceScan:
    return PcbDrcGlobalSeverityReportSourceScan(
        state=state,
        failure_code=failure_code,
        detail=detail,
        source_sha256=source_sha256,
        observed_sha256=observed_sha256,
        **common,
    )
