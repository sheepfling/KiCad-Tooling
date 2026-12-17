"""Calibrate DRC UUID retention against exact native KiCad reports."""

import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_kicad_drc_findings
from kicad_tooling.hwrepo.pcb_drc_exclusion_identity import possible_drc_exclusion_findings
from kicad_tooling.hwrepo.pcb_drc_project_settings import PcbDrcExclusion
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

FIXTURES = Path(__file__).parent / "fixtures/design_lint/drc-clearance-clamp"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]


@pytest.mark.parametrize(("version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_drc_preserves_board_item_uuids(tmp_path: Path, version: str, image: str) -> None:
    shutil.copyfile(FIXTURES / "inside.kicad_pcb", tmp_path / "board.kicad_pcb")
    shutil.copyfile(FIXTURES / "board.kicad_pro", tmp_path / "board.kicad_pro")
    shutil.copyfile(FIXTURES / "board.kicad_dru", tmp_path / "board.kicad_dru")
    report = tmp_path / "report.json"
    command = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "pcb",
            "drc",
            "--format",
            "json",
            "--severity-all",
            "--output",
            str(report),
            str(tmp_path / "board.kicad_pcb"),
        ),
        tmp_path,
        home_directory="kicad-drc-item-identity",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    parsed = read_kicad_drc_findings(report)
    assert parsed.version == version
    finding = next(item for item in parsed.findings if item.rule == "copper_edge_clearance")
    assert {item.uuid for item in finding.items} == {
        "00000000-0000-0000-0000-000000000010",
        "00000000-0000-0000-0000-000000000001",
    }


@pytest.mark.parametrize(("version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_saved_exclusion_matches_rule_and_item_identity(
    tmp_path: Path, version: str, image: str
) -> None:
    shutil.copyfile(FIXTURES / "inside.kicad_pcb", tmp_path / "board.kicad_pcb")
    shutil.copyfile(FIXTURES / "board.kicad_dru", tmp_path / "board.kicad_dru")
    project = json.loads((FIXTURES / "board.kicad_pro").read_text(encoding="utf-8"))
    exclusion = PcbDrcExclusion(
        "copper_edge_clearance|600000000|450000000|"
        "00000000-0000-0000-0000-000000000010|00000000-0000-0000-0000-000000000001",
        "synthetic",
    )
    project.setdefault("board", {}).setdefault("design_settings", {})["drc_exclusions"] = [
        [exclusion.marker, exclusion.comment]
    ]
    (tmp_path / "board.kicad_pro").write_text(json.dumps(project), encoding="utf-8")
    report = tmp_path / "report.json"
    command = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "pcb",
            "drc",
            "--format",
            "json",
            "--severity-all",
            "--output",
            str(report),
            str(tmp_path / "board.kicad_pcb"),
        ),
        tmp_path,
        home_directory="kicad-drc-exclusion-identity",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    parsed = read_kicad_drc_findings(report)
    assert parsed.version == version
    matches = possible_drc_exclusion_findings(exclusion, parsed.findings)
    assert len(matches) == 1
    assert matches[0].exclusion_comment == "synthetic"


@pytest.mark.parametrize(("version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_unconnected_exclusion_uses_layer_and_item_ids(
    tmp_path: Path, version: str, image: str
) -> None:
    fixture = Path(__file__).parent / "fixtures/design_lint/drc-unconnected-exclusion"
    shutil.copyfile(fixture / "board.kicad_pcb", tmp_path / "board.kicad_pcb")
    exclusion = PcbDrcExclusion(
        "unconnected_items|5000000|5000000|F.Cu|0|"
        "00000000-0000-0000-0000-000000000001|00000000-0000-0000-0000-000000000002",
        "Synthetic open",
    )
    project = {
        "board": {"design_settings": {"drc_exclusions": [[exclusion.marker, exclusion.comment]]}}
    }
    (tmp_path / "board.kicad_pro").write_text(json.dumps(project), encoding="utf-8")
    report = tmp_path / "report.json"
    command = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "pcb",
            "drc",
            "--format",
            "json",
            "--severity-all",
            "--output",
            str(report),
            str(tmp_path / "board.kicad_pcb"),
        ),
        tmp_path,
        home_directory="kicad-unconnected-exclusion",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    parsed = read_kicad_drc_findings(report)
    assert parsed.version == version
    matches = possible_drc_exclusion_findings(exclusion, parsed.findings)
    assert len(matches) == 1
    assert matches[0].category == "unconnected_items"
    assert matches[0].exclusion_comment == exclusion.comment
