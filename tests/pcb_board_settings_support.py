"""Source-binding helpers for PCB board-file DRC setting regressions."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import ProjectConfig, ProjectKind

PROJECT_RELATIVE = "projects/controller.kicad_pro"
BOARD_RELATIVE = "projects/controller.kicad_pcb"


def synthetic_pcb_board_settings_project(
    tmp_path: Path,
    board_source: str,
    *,
    version: str = "10.0.5",
    kind: ProjectKind = ProjectKind.PCB,
    project_source: str = '{"board":{"design_settings":{"rules":{}}}}\n',
) -> tuple[Path, Path, Path, ProjectConfig, dict[str, str]]:
    """Bind one synthetic board settings source and its project anchor."""
    root = tmp_path / "repository"
    project = root / PROJECT_RELATIVE
    board = root / BOARD_RELATIVE
    project.parent.mkdir(parents=True)
    project.write_text(project_source, encoding="utf-8")
    board.write_text(board_source, encoding="utf-8")
    config = cast(
        ProjectConfig,
        SimpleNamespace(kind=kind, project=PROJECT_RELATIVE, kicad_version=version),
    )
    return (
        root,
        project,
        board,
        config,
        {
            PROJECT_RELATIVE: digest(project),
            BOARD_RELATIVE: digest(board),
        },
    )
