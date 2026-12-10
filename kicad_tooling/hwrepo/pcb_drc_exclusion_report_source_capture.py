"""Capture exact project-settings bytes for persisted PCB DRC exclusions."""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict

from .content_digest import digest_bytes
from .contracts import read_regular_bytes, repo_path
from .model_primitives import Digest, RepositoryPath
from .pcb_drc_exclusion_report_source_models import (
    PcbDrcExclusionReportSourceFailureCode,
    PcbDrcExclusionReportSourceScan,
    PcbDrcExclusionReportSourceScanState,
)
from .pcb_drc_project_settings import (
    is_supported_pcb_drc_exclusion_version,
    pcb_drc_exclusion_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


class _CaptureIdentity(TypedDict):
    project_path: RepositoryPath
    project_kind: ProjectKind
    kicad_version: str


def capture_pcb_drc_exclusion_report_source_scan(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> PcbDrcExclusionReportSourceScan:
    """Parse one stable settings read and bind it to the selected source inventory."""
    common: _CaptureIdentity = {
        "project_path": config.project,
        "project_kind": config.kind,
        "kicad_version": config.kicad_version,
    }
    if config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return PcbDrcExclusionReportSourceScan(
            state="OUT_OF_SCOPE_PROJECT_KIND",
            **common,
        )
    if not is_supported_pcb_drc_exclusion_version(config.kicad_version):
        return PcbDrcExclusionReportSourceScan(
            state="UNSUPPORTED_KICAD_VERSION",
            **common,
        )

    root = root.resolve()
    project_path = config.project
    expected_sha256 = source_hashes.get(project_path)
    try:
        settings_file = repo_path(root, project_path)
    except ValueError as exc:
        return _failure(
            "INVALID_PATH",
            "invalid_repository_path",
            f"{project_path}: PCB DRC exclusion settings path is invalid: {exc}",
            common=common,
            source_sha256=expected_sha256,
        )

    if settings_file.is_symlink():
        return _failure(
            "INVALID_PATH",
            "not_regular_file",
            "KiCad project settings path is not a regular file",
            common=common,
            source_sha256=expected_sha256,
        )
    if not settings_file.exists():
        if expected_sha256 is None:
            return PcbDrcExclusionReportSourceScan(state="ABSENT", **common)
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
        raw_document = read_regular_bytes(settings_file).content
    except ValueError as exc:
        return _failure(
            "SOURCE_CHANGED" if expected_sha256 is not None else "MALFORMED",
            "source_changed" if expected_sha256 is not None else "read_failed",
            f"{project_path}: could not capture stable PCB DRC exclusion settings: {exc}",
            common=common,
            source_sha256=expected_sha256,
        )
    except OSError as exc:
        state: PcbDrcExclusionReportSourceScanState = (
            "SOURCE_CHANGED" if expected_sha256 is not None else "MALFORMED"
        )
        code: PcbDrcExclusionReportSourceFailureCode = (
            "source_changed" if expected_sha256 is not None else "read_failed"
        )
        return _failure(
            state,
            code,
            f"{project_path}: could not read PCB DRC exclusion settings: {exc}",
            common=common,
            source_sha256=expected_sha256,
        )

    observed_sha256 = digest_bytes(raw_document)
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
        parsed = pcb_drc_exclusion_settings(document)
    except (TypeError, ValueError) as exc:
        return _failure(
            "MALFORMED",
            "malformed_settings",
            f"{project_path}: could not parse PCB DRC exclusion settings: {exc}",
            common=common,
            source_sha256=expected_sha256,
            observed_sha256=observed_sha256,
        )

    return PcbDrcExclusionReportSourceScan(
        state="SOURCE_BOUND",
        **common,
        source_sha256=expected_sha256,
        observed_sha256=observed_sha256,
        exclusion_list_present=parsed.exclusion_list_present,
        exclusions=parsed.exclusions,
    )


def _failure(
    state: PcbDrcExclusionReportSourceScanState,
    code: PcbDrcExclusionReportSourceFailureCode,
    detail: str,
    *,
    common: _CaptureIdentity,
    source_sha256: Digest | None = None,
    observed_sha256: Digest | None = None,
) -> PcbDrcExclusionReportSourceScan:
    return PcbDrcExclusionReportSourceScan(
        state=state,
        **common,
        source_sha256=source_sha256,
        observed_sha256=observed_sha256,
        failure_code=code,
        detail=detail,
    )
