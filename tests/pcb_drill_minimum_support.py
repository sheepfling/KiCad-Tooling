"""Small source-binding helpers shared by native drill-floor lint tests."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import ProjectConfig, ProjectKind

PROJECT_RELATIVE = "projects/controller.kicad_pro"


def synthetic_pcb_settings_project(
    tmp_path: Path,
    settings_source: str,
    *,
    version: str = "10.0.5",
    kind: ProjectKind = ProjectKind.PCB,
) -> tuple[Path, Path, ProjectConfig, dict[str, str]]:
    """Bind one synthetic KiCad settings document into a temporary project root."""
    root = tmp_path / "repository"
    project = root / PROJECT_RELATIVE
    project.parent.mkdir(parents=True)
    project.write_text(settings_source, encoding="utf-8")
    config = cast(
        ProjectConfig,
        SimpleNamespace(kind=kind, project=PROJECT_RELATIVE, kicad_version=version),
    )
    return root, project, config, {PROJECT_RELATIVE: digest(project)}
