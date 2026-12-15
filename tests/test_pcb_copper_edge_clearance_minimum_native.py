"""Exact-version native DRC response to the configured copper-to-edge minimum."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.copper_edge_clearance_minimum_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-copper-edge-clearance-minimum"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_COPPER_EDGE_CLEARANCE_MINIMUM_FIXTURES") != "1",
        reason="native copper-to-edge minimum fixtures run in the digest-pinned acceptance lane",
    ),
]


def _run_drc(image: str, settings_case: str, root: Path, run_name: str) -> tuple[str, ...]:
    case_root = root / run_name
    case_root.mkdir()
    shutil.copyfile(FIXTURES / "board.kicad_pcb", case_root / "board.kicad_pcb")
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
        home_directory="kicad-pcb-copper-edge-clearance-minimum",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    observed = read_native_pcb_drc_fixture_report(report)
    assert observed.kicad_version == image.split(":")[1].split("@")[0]
    if settings_case == "default":
        payload = json.loads(report.read_text(encoding="utf-8"))
        assert any(
            item.get("type") == "copper_edge_clearance"
            and "edge clearance 0.5000 mm" in item.get("description", "")
            for item in payload["violations"]
        )
    return observed.violation_types


@pytest.mark.parametrize("kicad_version,image", tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_drc_enforces_copper_edge_floor_and_exact_boundary(
    tmp_path: Path, kicad_version: str, image: str
) -> None:
    enforced = _run_drc(image, "enforced", tmp_path, "enforced-fault")
    boundary = _run_drc(image, "boundary", tmp_path, "exact-boundary")
    underconfigured = _run_drc(image, "underconfigured", tmp_path, "underconfigured-fault")
    default = _run_drc(image, "default", tmp_path, "default-floor")

    assert "copper_edge_clearance" in enforced, (kicad_version, enforced)
    assert "copper_edge_clearance" not in boundary, (kicad_version, boundary)
    assert "copper_edge_clearance" not in underconfigured, (kicad_version, underconfigured)
    assert "copper_edge_clearance" in default, (kicad_version, default)
