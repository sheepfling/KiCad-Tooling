"""Exact-version native DRC response to a configured microvia drill minimum."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.microvia_drill_minimum_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-microvia-drill-minimum"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_MICROVIA_DRILL_MINIMUM_FIXTURES") != "1",
        reason="native microvia drill fixtures run in the digest-pinned package acceptance lane",
    ),
]


def _run_drc(
    image: str,
    board_case: str,
    settings_case: str,
    root: Path,
    run_name: str,
) -> tuple[str, ...]:
    case_root = root / run_name
    case_root.mkdir()
    shutil.copyfile(FIXTURES / f"{board_case}.kicad_pcb", case_root / "board.kicad_pcb")
    shutil.copyfile(FIXTURES / f"{settings_case}.kicad_pro", case_root / "board.kicad_pro")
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
        home_directory="kicad-pcb-microvia-drill-minimum",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    observed = read_native_pcb_drc_fixture_report(report)
    assert observed.kicad_version == image.split(":")[1].split("@")[0]
    return observed.violation_types


@pytest.mark.parametrize(("kicad_version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_microvia_drc_enforces_configured_minimum_and_exact_boundary(
    tmp_path: Path,
    kicad_version: str,
    image: str,
) -> None:
    enforced_fault = _run_drc(image, "fault", "enforced", tmp_path, "enforced-fault")
    exact_boundary = _run_drc(image, "control", "enforced", tmp_path, "exact-boundary")
    underconfigured_fault = _run_drc(
        image, "fault", "underconfigured", tmp_path, "underconfigured-fault"
    )

    assert "microvia_drill_out_of_range" in enforced_fault, (kicad_version, enforced_fault)
    assert "microvia_drill_out_of_range" not in exact_boundary, (kicad_version, exact_boundary)
    assert "microvia_drill_out_of_range" not in underconfigured_fault, (
        kicad_version,
        underconfigured_fault,
    )
