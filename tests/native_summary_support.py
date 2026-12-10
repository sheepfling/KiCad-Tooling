"""Shared mutation helpers for native-summary binding regressions."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.catalog_source_models import CatalogSourceIdentity
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.findings_view_models import FindingsViewReport
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary


def replace_native_summary_catalog_digest(root: Path, findings_path: Path) -> None:
    """Change only catalog identity while preserving the findings summary binding."""
    findings = read_model(findings_path, FindingsViewReport)
    summary_path = Path(findings.native_summary or "")
    if not summary_path.is_absolute():
        summary_path = root / summary_path
    summary = read_model(summary_path, ValidationSummary)
    source = summary.toolchains_catalog_source
    if source is None:
        raise ValueError("Synthetic native summary lacks its captured toolchain catalog")
    changed_source = CatalogSourceIdentity(
        path=source.path,
        sha256=("f" * 64 if source.sha256 != "f" * 64 else "e" * 64),
    )
    write_model(
        summary_path,
        summary.model_copy(update={"toolchains_catalog_source": changed_source}),
    )
    write_model(
        findings_path,
        findings.model_copy(update={"native_summary_sha256": digest(summary_path)}),
    )
