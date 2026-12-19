"""Characterize native microvia diameter reporting with a through-via control."""

import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.netclass_microvia_diameter_below_minimum"
BOARD = Path(__file__).parent / "fixtures/design_lint/pcb-netclass-microvia-diameter.kicad_pcb"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_NETCLASS_MICROVIA_DIAMETER") != "1",
        reason="Native microvia diameter controls require pinned KiCad containers",
    ),
]


@pytest.mark.parametrize(("version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_microvia_diameter_floor(version: str, image: str, tmp_path: Path) -> None:
    for name, through_floor, micro_floor in (("micro", 0.6, 1.5), ("through", 1.5, 0.6)):
        case = tmp_path / name
        case.mkdir()
        shutil.copyfile(BOARD, case / "board.kicad_pcb")
        (case / "board.kicad_pro").write_text(
            json.dumps(
                {
                    "meta": {"version": 3},
                    "board": {
                        "design_settings": {
                            "rules": {
                                "min_via_diameter": through_floor,
                                "min_microvia_diameter": micro_floor,
                            },
                            "rule_severities": {"via_diameter": "error"},
                        }
                    },
                }
            ),
            encoding="utf-8",
        )
        report = tmp_path / f"{name}.json"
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
                str(case / "board.kicad_pcb"),
            ),
            tmp_path,
            home_directory="kicad-netclass-microvia-diameter",
        )
        assert command.error is None and command.returncode in {0, 5}, command.model_dump_json()
        observed = read_native_pcb_drc_fixture_report(report)
        assert observed.kicad_version == version
        violations = json.loads(report.read_text(encoding="utf-8"))["violations"]
        assert all(item["type"] != "invalid_outline" for item in violations)
        positions = {
            (item["pos"]["x"], item["pos"]["y"])
            for violation in violations
            if violation["type"] == "via_diameter"
            for item in violation["items"]
        }
        assert positions == (set() if name == "micro" else {(15.0, 5.0), (20.0, 5.0)})
