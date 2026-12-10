"""Validate native summary identity against project-owned source and toolchain."""

from __future__ import annotations

from .catalog_source_models import CatalogSourceIdentity
from .native_project_validation_models import ValidationSummary
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def validate_native_toolchain(
    summary: ValidationSummary,
    config: ProjectConfig,
    expected_catalog_source: CatalogSourceIdentity | None = None,
) -> None:
    """Require native evidence to match the selected toolchain and, when supplied, catalog bytes."""
    check = summary.checks.get("toolchain")
    if (
        check is None
        or check.status != "PASS"
        or check.error is not None
        or check.observed_version != config.kicad_version
        or check.image != config.image
    ):
        raise ValueError(
            "Native summary toolchain version or image differs from the current "
            "project configuration; rerun native KiCad validation"
        )
    if expected_catalog_source is not None:
        recorded_source = summary.toolchains_catalog_source
        if recorded_source is None:
            raise ValueError("Native summary has no toolchain-catalog source identity")
        if recorded_source != expected_catalog_source:
            raise ValueError("Native summary toolchain-catalog source differs from current project")
        source_check = summary.checks.get("project_configuration_sources")
        if (
            source_check is None
            or source_check.status != "PASS"
            or source_check.error is not None
            or source_check.source_hashes.get(expected_catalog_source.path)
            != expected_catalog_source.sha256
        ):
            raise ValueError("Native summary toolchain-catalog source check did not pass")


def validate_native_summary_binding(
    summary: ValidationSummary,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
    expected_catalog_source: CatalogSourceIdentity | None = None,
) -> None:
    """Check the project, exact toolchain, and completed source-scope receipts."""
    if summary.project_id != config.project_id or summary.project_kind is not config.kind:
        raise ValueError("Native summary belongs to another project or project kind")
    validate_native_toolchain(summary, config, expected_catalog_source)
    for key in ("source_scope", "source_unchanged"):
        check = summary.checks.get(key)
        if (
            check is None
            or check.status != "PASS"
            or check.error is not None
            or check.source_hashes != source_hashes
        ):
            raise ValueError(f"Native {key} hashes do not match current declared source")
