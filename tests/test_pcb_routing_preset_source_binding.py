"""Reject stale source and forged findings across routing preset reviews."""

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Protocol, cast

import pytest

from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_track_preset_floor_review import track_preset_floor_candidates
from kicad_tooling.hwrepo.pcb_via_preset_annular_floor_review import (
    via_preset_annular_floor_candidates,
)
from kicad_tooling.hwrepo.pcb_via_preset_annulus_review import via_preset_annulus_candidates
from kicad_tooling.hwrepo.pcb_via_preset_floor_review import via_preset_floor_candidates
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


class _Review(Protocol):
    def __call__(
        self, root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
    ) -> tuple[Candidate, ...]: ...


@pytest.mark.parametrize(
    "review",
    [
        track_preset_floor_candidates,
        via_preset_annulus_candidates,
        via_preset_floor_candidates,
        via_preset_annular_floor_candidates,
    ],
)
def test_preset_candidates_require_current_source(tmp_path: Path, review: _Review) -> None:
    project = tmp_path / "board.kicad_pro"
    project.write_text(
        json.dumps(
            {
                "board": {
                    "design_settings": {
                        "track_widths": [0.1],
                        "via_dimensions": [
                            {"diameter": 0.2, "drill": 0.3},
                            {"diameter": 0.35, "drill": 0.3},
                        ],
                        "rules": {
                            "min_track_width": 0.2,
                            "min_via_diameter": 0.6,
                            "min_through_hole_diameter": 0.3,
                            "min_via_annular_width": 0.05,
                        },
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    config = cast(
        ProjectConfig,
        SimpleNamespace(kind=ProjectKind.PCB, project=project.name, kicad_version="10.0.5"),
    )
    hashes = {project.name: digest(project)}
    candidates = review(tmp_path, config, hashes)
    assert candidates
    assert candidates[0].evidence["source_sha256"] == (hashes[project.name],)
    with pytest.raises(ValueError, match="source evidence"):
        replace(candidates[0], message="Forged")
    project.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="differ from source-bound"):
        review(tmp_path, config, hashes)
