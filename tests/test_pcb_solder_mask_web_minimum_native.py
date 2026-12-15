"""Exact-version native DRC response to solder-mask web minimum settings."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.solder_mask_web_minimum_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-solder-mask-web-minimum"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_SOLDER_MASK_WEB_MINIMUM_FIXTURES") != "1",
        reason="native solder-mask web fixtures run in the digest-pinned acceptance lane",
    ),
]


def _run_drc(image: str, case: str, root: Path, run_name: str) -> tuple[str, ...]:
    case_root = root / run_name
    case_root.mkdir()
    shutil.copyfile(FIXTURES / f"{case}.kicad_pcb", case_root / "board.kicad_pcb")
    shutil.copyfile(FIXTURES / "board.kicad_pro", case_root / "board.kicad_pro")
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
        home_directory="kicad-pcb-solder-mask-web-minimum",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    observed = read_native_pcb_drc_fixture_report(report)
    assert observed.kicad_version == image.split(":")[1].split("@")[0]
    return observed.violation_types


@pytest.mark.parametrize("kicad_version", ("10.0.0", "10.0.5"))
def test_native_drc_enforces_solder_mask_web_floor_and_boundary(
    tmp_path: Path, kicad_version: str
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[kicad_version]
    fault = _run_drc(image, "fault", tmp_path, "minimum-above-web")
    boundary = _run_drc(image, "boundary", tmp_path, "exact-boundary")
    underconfigured = _run_drc(image, "underconfigured", tmp_path, "floor-below-requirement")
    default = _run_drc(image, "default", tmp_path, "absent-setting-default")

    assert "solder_mask_bridge" in fault, (kicad_version, fault)
    assert "solder_mask_bridge" not in boundary, (kicad_version, boundary)
    assert "solder_mask_bridge" not in underconfigured, (kicad_version, underconfigured)
    assert "solder_mask_bridge" not in default, (kicad_version, default)
