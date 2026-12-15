"""Exact-version native DRC response to silkscreen text-thickness settings."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.silkscreen_text_thickness_minimum_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-silkscreen-text-thickness-minimum"
BOARD_FIXTURE = FIXTURES.parent / "pcb-silkscreen-text-height-minimum/board.kicad_pcb"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_SILKSCREEN_TEXT_THICKNESS_MINIMUM_FIXTURES") != "1",
        reason="native silkscreen text-thickness fixtures run in the digest-pinned acceptance lane",
    ),
]


def _run_drc(image: str, case: str, root: Path, run_name: str) -> tuple[str, ...]:
    case_root = root / run_name
    case_root.mkdir()
    shutil.copyfile(BOARD_FIXTURE, case_root / "board.kicad_pcb")
    shutil.copyfile(FIXTURES / f"{case}.kicad_pro", case_root / "board.kicad_pro")
    report = root / f"{run_name}.drc.json"
    command = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "pcb",
            "drc",
            "--format",
            "json",
            "--severity-all",
            "--exit-code-violations",
            "--output",
            str(report),
            str(case_root / "board.kicad_pcb"),
        ),
        root,
        home_directory="kicad-pcb-silkscreen-text-thickness-minimum",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    observed = read_native_pcb_drc_fixture_report(report)
    assert observed.kicad_version == image.split(":")[1].split("@")[0]
    return observed.violation_types


@pytest.mark.parametrize("kicad_version", ("10.0.0", "10.0.5"))
def test_native_drc_enforces_text_thickness_floor_and_exact_boundary(
    tmp_path: Path, kicad_version: str
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[kicad_version]
    fault = _run_drc(image, "fault", tmp_path, "minimum-above-effective-thickness")
    boundary = _run_drc(image, "native-boundary", tmp_path, "exact-effective-boundary")
    underconfigured = _run_drc(
        image, "underconfigured", tmp_path, "floor-below-effective-thickness"
    )
    default = _run_drc(image, "default", tmp_path, "absent-setting")

    assert "text_thickness" in fault, (kicad_version, fault)
    assert "text_thickness" not in boundary, (kicad_version, boundary)
    assert "text_thickness" not in underconfigured, (kicad_version, underconfigured)
    assert "text_thickness" in default, (kicad_version, default)
