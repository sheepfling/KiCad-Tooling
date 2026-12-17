"""Native same-net same-net physical clearance rule controls."""

import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.physical_clearance_rule_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-physical-clearance-rule"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_PHYSICAL_CLEARANCE_RULE_FIXTURES") != "1",
        reason="native physical clearance rules run in the digest-pinned acceptance lane",
    ),
]


def _run_drc(image: str, root: Path, case: str) -> tuple[str, ...]:
    directory = root / case
    directory.mkdir()
    for name in ("board.kicad_pcb", "board.kicad_pro"):
        shutil.copyfile(FIXTURES / name, directory / name)
    shutil.copyfile(FIXTURES / f"{case}.kicad_dru", directory / "board.kicad_dru")
    report = root / f"{case}.json"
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
            str(directory / "board.kicad_pcb"),
        ),
        root,
        home_directory="kicad-physical-clearance-rule",
    )
    assert command.error is None and command.returncode in {0, 5}, command.model_dump_json()
    observed = read_native_pcb_drc_fixture_report(report)
    assert observed.kicad_version == image.split(":")[1].split("@")[0]
    return observed.violation_types


@pytest.mark.parametrize(("kicad_version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_physical_clearance_same_net_gap(
    tmp_path: Path, kicad_version: str, image: str
) -> None:
    fault = _run_drc(image, tmp_path, "fault")
    boundary = _run_drc(image, tmp_path, "boundary")
    weaker = _run_drc(image, tmp_path, "weaker")
    assert "clearance" in fault, (kicad_version, fault)
    assert "clearance" not in boundary, (kicad_version, boundary)
    assert "clearance" not in weaker, (kicad_version, weaker)
