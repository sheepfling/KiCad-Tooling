"""Source-bound review candidates for PCB DRC severity changes."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .contracts import repo_path
from .design_lint_pcb_drc_global_severity_candidate_evidence import (
    WARNING_DEFAULT_DRC_SUPPORTED_VERSIONS,
    PcbDrcSeverityCandidate,
    SourceBoundPcbDrcSettings,
)
from .pcb_drc_global_severity_candidates import (
    downgraded_electrical_drc_check_candidates_from_settings,
    downgraded_miscellaneous_drc_check_candidates_from_settings,
    downgraded_signal_integrity_drc_check_candidates_from_settings,
    ignored_core_native_drc_check_candidates_from_settings,
    ignored_dfm_native_drc_check_candidates_from_settings,
    ignored_warning_default_native_drc_check_candidates_from_settings,
    warning_core_native_drc_check_candidates_from_settings,
    warning_dfm_native_drc_check_candidates_from_settings,
)
from .evidence import digest
from .pcb_drc_project_settings import (
    PcbDrcCheckSeverity,
    configured_core_drc_check_severities,
    configured_dfm_drc_check_severities,
    configured_electrical_drc_check_severities,
    configured_miscellaneous_drc_check_severities,
    configured_signal_integrity_drc_check_severities,
    configured_warning_default_drc_check_severities,
)
from .project_models import (
    ProjectConfig,
    ProjectKind,
)
from .source_state_models import SourceHashInventory


def _source_bound_drc_settings(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
    *,
    supported_version_prefix: str = "10.",
    parse_severities: Callable[[str], tuple[PcbDrcCheckSeverity, ...]] = (
        configured_core_drc_check_severities
    ),
) -> SourceBoundPcbDrcSettings | None:
    if config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return None
    if not config.kicad_version.startswith(supported_version_prefix):
        return None

    root = root.resolve()
    relative = str(config.project)
    settings_file = repo_path(root, relative)
    expected_hash = source_hashes.get(relative)
    if not settings_file.exists():
        if expected_hash is not None:
            raise ValueError("Source-bound KiCad project settings disappeared during inspection")
        return None
    if not settings_file.is_file():
        raise ValueError("KiCad project settings path is not a regular file")
    if expected_hash is None:
        raise ValueError("KiCad project settings are outside source-bound project inputs")
    if digest(settings_file) != expected_hash:
        raise ValueError("KiCad project settings differ from source-bound project inputs")

    try:
        document = settings_file.read_text(encoding="utf-8")
        severities = parse_severities(document)
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise ValueError(
            f"{relative}: could not read supported PCB DRC severity settings: {exc}"
        ) from exc
    if digest(settings_file) != expected_hash:
        raise ValueError("KiCad project settings changed during design-lint inspection")
    return SourceBoundPcbDrcSettings(
        project_path=relative,
        source_sha256=expected_hash,
        project_kind=config.kind,
        kicad_version=config.kicad_version,
        configured_severities=severities,
    )


def ignored_core_native_drc_check_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Prompt when source-bound KiCad 10 settings suppress a core PCB DRC check."""
    settings = _source_bound_drc_settings(root, config, source_hashes)
    return (
        ()
        if settings is None
        else ignored_core_native_drc_check_candidates_from_settings(settings)
    )


def ignored_dfm_native_drc_check_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review KiCad 10.0 DFM checks documented with Error defaults but set to Ignore."""
    settings = _source_bound_drc_settings(
        root,
        config,
        source_hashes,
        supported_version_prefix="10.0.",
        parse_severities=configured_dfm_drc_check_severities,
    )
    return (
        () if settings is None else ignored_dfm_native_drc_check_candidates_from_settings(settings)
    )


def warning_core_native_drc_check_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default core PCB checks explicitly downgraded to Warning."""
    settings = _source_bound_drc_settings(root, config, source_hashes)
    return (
        () if settings is None else warning_core_native_drc_check_candidates_from_settings(settings)
    )


def warning_dfm_native_drc_check_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review KiCad 10.0 DFM checks documented with Error defaults but set to Warning."""
    settings = _source_bound_drc_settings(
        root,
        config,
        source_hashes,
        supported_version_prefix="10.0.",
        parse_severities=configured_dfm_drc_check_severities,
    )
    return (
        () if settings is None else warning_dfm_native_drc_check_candidates_from_settings(settings)
    )


def downgraded_signal_integrity_drc_check_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default KiCad 10.0 signal-integrity checks set below Error."""
    settings = _source_bound_drc_settings(
        root,
        config,
        source_hashes,
        supported_version_prefix="10.0.",
        parse_severities=configured_signal_integrity_drc_check_severities,
    )
    return (
        ()
        if settings is None
        else downgraded_signal_integrity_drc_check_candidates_from_settings(settings)
    )


def downgraded_electrical_drc_check_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default KiCad 10.0 electrical checks set below Error."""
    settings = _source_bound_drc_settings(
        root,
        config,
        source_hashes,
        supported_version_prefix="10.0.",
        parse_severities=configured_electrical_drc_check_severities,
    )
    return (
        () if settings is None else downgraded_electrical_drc_check_candidates_from_settings(settings)
    )


def downgraded_miscellaneous_drc_check_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default KiCad 10.0 miscellaneous checks set below Error."""
    settings = _source_bound_drc_settings(
        root,
        config,
        source_hashes,
        supported_version_prefix="10.0.",
        parse_severities=configured_miscellaneous_drc_check_severities,
    )
    return (
        () if settings is None else downgraded_miscellaneous_drc_check_candidates_from_settings(settings)
    )


def ignored_warning_default_native_drc_check_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Warning-default KiCad DRC checks explicitly disabled as Ignore."""
    if config.kicad_version not in WARNING_DEFAULT_DRC_SUPPORTED_VERSIONS:
        return ()
    settings = _source_bound_drc_settings(
        root,
        config,
        source_hashes,
        supported_version_prefix="10.0.",
        parse_severities=configured_warning_default_drc_check_severities,
    )
    return (
        ()
        if settings is None
        else ignored_warning_default_native_drc_check_candidates_from_settings(settings)
    )
