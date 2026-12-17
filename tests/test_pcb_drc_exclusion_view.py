"""Source binding and version boundaries for saved exclusion review matches."""

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_drc_findings import (
    NativeDrcFinding,
    NativeDrcItem,
    NativeDrcReport,
)
from kicad_tooling.hwrepo.pcb_drc_exclusion_view import possible_saved_exclusion_markers
from kicad_tooling.hwrepo.pcb_drc_project_settings import PcbDrcExclusion
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


A = "00000000-0000-0000-0000-000000000001"
B = "00000000-0000-0000-0000-000000000010"
EXCLUSION = PcbDrcExclusion(f"clearance|-100|200|{A}|{B}", "reviewed")
FINDING = NativeDrcFinding(
    "violations",
    "clearance",
    "error",
    "Clearance",
    True,
    (NativeDrcItem("A", 0, 0, A), NativeDrcItem("B", 1, 1, B)),
)


def test_saved_matches_require_current_source_and_supported_version(tmp_path: Path) -> None:
    project = tmp_path / "board.kicad_pro"
    project.write_text(
        json.dumps(
            {"board": {"design_settings": {"drc_exclusions": [[EXCLUSION.marker, "reviewed"]]}}}
        ),
        encoding="utf-8",
    )
    config = cast(
        ProjectConfig,
        SimpleNamespace(kind=ProjectKind.PCB, project=project.name, kicad_version="10.0.5"),
    )
    report = NativeDrcReport("10.0.5", "board.kicad_pcb", "mm", (FINDING,))
    hashes = {project.name: digest(project)}
    assert possible_saved_exclusion_markers(tmp_path, config, hashes, report) == {
        FINDING: (EXCLUSION.marker,)
    }
    assert (
        possible_saved_exclusion_markers(
            tmp_path, config, hashes, replace(report, version="10.0.0")
        )
        == {}
    )
    with pytest.raises(ValueError, match="outside source-bound"):
        possible_saved_exclusion_markers(tmp_path, config, {}, report)
