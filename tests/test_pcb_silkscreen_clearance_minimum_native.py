"""Exact-version native DRC for project-authored silk clearance rules."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.silkscreen_clearance_minimum_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-silkscreen-clearance-minimum"
NATIVE_FIXTURE = "KICAD_RUN_NATIVE_PCB_SILKSCREEN_CLEARANCE_MINIMUM_FIXTURES"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_SILKSCREEN_CLEARANCE_MINIMUM_FIXTURES") != "1",
        reason="native silkscreen-clearance rules run in the digest-pinned acceptance lane",
    ),
]


def _run_drc(
    image: str,
    root: Path,
    run_name: str,
    rules_case: str | None,
) -> tuple[str, ...]:
    case_root = root / run_name
    case_root.mkdir()
    shutil.copyfile(FIXTURES / "board.kicad_pcb", case_root / "board.kicad_pcb")
    shutil.copyfile(FIXTURES / "board.kicad_pro", case_root / "board.kicad_pro")
    if rules_case is not None:
        shutil.copyfile(FIXTURES / f"{rules_case}.kicad_dru", case_root / "board.kicad_dru")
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
        home_directory="kicad-pcb-silkscreen-clearance-minimum",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    observed = read_native_pcb_drc_fixture_report(report)
    assert observed.kicad_version == image.split(":")[1].split("@")[0]
    return observed.violation_types


@pytest.mark.parametrize(("kicad_version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_custom_silk_clearance_rule_enforces_pad_mask_gap(
    tmp_path: Path,
    kicad_version: str,
    image: str,
) -> None:
    fault = _run_drc(image, tmp_path, "strict-rule-fault", "fault")
    boundary = _run_drc(image, tmp_path, "exact-0.075mm-boundary", "native-boundary")
    weaker = _run_drc(image, tmp_path, "weaker-rule-control", "weaker")
    project_setting_only = _run_drc(image, tmp_path, "project-setting-only", None)

    assert "silk_over_copper" in fault, (kicad_version, fault)
    assert "silk_over_copper" not in boundary, (kicad_version, boundary)
    assert "silk_over_copper" not in weaker, (kicad_version, weaker)
    assert "silk_over_copper" not in project_setting_only, (kicad_version, project_setting_only)
