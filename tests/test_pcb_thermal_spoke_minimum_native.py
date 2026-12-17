"""Verify thermal-spoke floor semantics using exact native KiCad DRC."""

import json
import os
import shutil
from pathlib import Path

import pytest

from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.thermal_spoke_minimum_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-thermal-spoke-minimum"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_THERMAL_SPOKE_MINIMUM_FIXTURES") != "1",
        reason="native thermal-spoke fixtures run in the digest-pinned acceptance lane",
    ),
]


def _thermal_violations(image: str, root: Path, setting: str, board: str) -> tuple[str, ...]:
    case = root / f"{setting}-{board}"
    case.mkdir()
    shutil.copyfile(FIXTURES / f"{board}.kicad_pcb", case / "board.kicad_pcb")
    shutil.copyfile(FIXTURES / f"{setting}.kicad_pro", case / "board.kicad_pro")
    report = case / "report.json"
    command = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "pcb",
            "drc",
            "--refill-zones",
            "--format",
            "json",
            "--severity-all",
            "-o",
            str(report),
            str(case / "board.kicad_pcb"),
        ),
        root,
        home_directory="kicad-thermal-spoke-minimum",
    )
    assert command.error is None and command.returncode == 0, command.model_dump_json()
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert payload["kicad_version"] == image.split(":")[1].split("@")[0]
    return tuple(v["description"] for v in payload["violations"] if v["type"] == "starved_thermal")


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_thermal_spoke_floor_and_boundary(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    assert _thermal_violations(image, tmp_path, "underconfigured", "board") == ()
    assert _thermal_violations(image, tmp_path, "boundary", "board") == ()
    assert any("actual 3" in v for v in _thermal_violations(image, tmp_path, "enforced", "board"))
    assert any("count 2" in v for v in _thermal_violations(image, tmp_path, "default", "starved"))
    assert _thermal_violations(image, tmp_path, "disabled", "starved") == ()
