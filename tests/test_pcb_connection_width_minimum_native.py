"""Verify board-wide connection width with exact native KiCad DRC."""

import json
import os
import shutil
from pathlib import Path

import pytest

from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.connection_width_minimum_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-connection-width-minimum"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_CONNECTION_WIDTH_MINIMUM_FIXTURES") != "1",
        reason="native connection-width fixtures run in the digest-pinned acceptance lane",
    ),
]


def _violations(image: str, root: Path, setting: str) -> tuple[str, ...]:
    case = root / setting
    case.mkdir()
    shutil.copyfile(FIXTURES / "board.kicad_pcb", case / "board.kicad_pcb")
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
        home_directory="kicad-connection-width-minimum",
    )
    assert command.error is None and command.returncode == 0, command.model_dump_json()
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert payload["kicad_version"] == image.split(":")[1].split("@")[0]
    return tuple(v["description"] for v in payload["violations"] if v["type"] == "connection_width")


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_connection_width_floor_and_boundary(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    assert _violations(image, tmp_path, "underconfigured") == ()
    assert _violations(image, tmp_path, "boundary") == ()
    assert _violations(image, tmp_path, "default") == ()
    assert _violations(image, tmp_path, "disabled") == ()
    assert any("actual 0.1500 mm" in v for v in _violations(image, tmp_path, "enforced"))
