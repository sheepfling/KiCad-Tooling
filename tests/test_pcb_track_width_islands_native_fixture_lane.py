"""Digest-pinned native KiCad captures for synthetic width-island controls."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.contracts import repo_path
from kicad_tooling.hwrepo.design_lint_pcb_geometry_capture import capture_pcb_geometry_source
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.pcb_track_width_consistency_models import (
    PcbTrackWidthConsistencyMap,
)
from kicad_tooling.hwrepo.pcb_track_width_islands import (
    RULE_ID,
    short_track_width_island_candidates,
)
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_TRACK_WIDTH_ISLAND_FIXTURES") != "1",
        reason="track-width island snapshots require digest-pinned KiCad containers",
    ),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-track-width-islands"
OPTIONS = PcbTrackWidthConsistencyMap(
    basis="Synthetic project-selected width-island review threshold",
    max_island_length_um=3000,
)
_SHA = "a" * 64
_CASES = {
    "fault": "fault",
    "over-threshold-control": "control-over-threshold",
    "uniform-control": "control-uniform",
    "branch-control": "control-branch",
}


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_width_island_fault_and_controls_repeat_on_exact_versions(
    tmp_path: Path, version: str
) -> None:
    observed = {}
    for case, fixture in _CASES.items():
        repeated = []
        for repetition in ("first", "repeat"):
            root, _native = synthetic_design_lint_project(
                tmp_path / f"{version}-{case}-{repetition}",
                DesignLintPolicy(),
                kicad_version=version,
                image=PINNED_NATIVE_KICAD_IMAGES[version],
                board_source=(FIXTURES / f"{fixture}.kicad_pcb").read_text(encoding="utf-8"),
            )
            config = selected_config(root, "controller")
            assert config.kicad_version == version
            assert config.image == PINNED_NATIVE_KICAD_IMAGES[version]
            board_path = repo_path(root, config.project).with_suffix(".kicad_pcb")
            shutil.copyfile(FIXTURES / "fp-lib-table", board_path.parent / "fp-lib-table")
            shutil.copytree(
                FIXTURES / "Synthetic.pretty",
                board_path.parent / "Synthetic.pretty",
            )
            drc_output = root / "build" / f"native-drc-{case}-{repetition}"
            drc_output.mkdir(parents=True)
            drc_json = drc_output / "drc.json"
            drc = execute_kicad_cli(
                config.image,
                (
                    "kicad-cli",
                    "pcb",
                    "drc",
                    "--severity-all",
                    "--format",
                    "json",
                    "--output",
                    str(drc_json),
                    str(board_path),
                ),
                root,
                home_directory=f"track-width-{version}-{case}-{repetition}",
            )
            assert drc.error is None, drc.model_dump_json(indent=2)
            assert drc.returncode == 0, drc.model_dump_json(indent=2)
            drc_report = json.loads(drc_json.read_text(encoding="utf-8"))
            assert drc_report["violations"] == [], drc_report
            assert drc_report["unconnected_items"] == [], drc_report
            source_hashes = hash_project_sources(root, config.source_roots)
            coach = ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id=config.project_id,
                project_kind=config.kind,
                source_hashes=source_hashes,
                netlist_sha256=_SHA,
            )
            evidence = capture_pcb_geometry_source(
                root,
                config,
                coach,
                root / "build" / "design-lint" / "track-width-island",
            )
            assert evidence.snapshot.kicad_version == version
            assert evidence.snapshot.image == config.image
            repeated.append(short_track_width_island_candidates(OPTIONS, evidence, _SHA))
        assert repeated[0] == repeated[1]
        observed[case] = repeated[0]

    assert len(observed["fault"]) == 1
    (finding,) = observed["fault"]
    assert finding.rule_id == RULE_ID
    assert finding.evidence["island_length_nm"] == ("3000000",)
    assert finding.evidence["kicad_version"] == (version,)
    assert observed["over-threshold-control"] == ()
    assert observed["uniform-control"] == ()
    assert observed["branch-control"] == ()
