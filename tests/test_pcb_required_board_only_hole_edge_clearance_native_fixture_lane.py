"""Exact-version native test for board-only NPTH edge-clearance rules."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.required_board_only_hole_edge_clearance"
FIXTURES = (
    Path(__file__).parent / "fixtures/design_lint/pcb-required-board-only-hole-edge-clearance"
)
EXPECTED_FIXTURE_DIGESTS = {
    "board.kicad_dru": "476a2a075e6c07f3f930adcb508e4c33209f47468a25718447e7db30638c0a98",
    "board.kicad_pro": "8a425ec5146b893183eb7105d263ccab994c53d1775d8385e42407ca5bdb741d",
    "control.kicad_pcb": "3de2e4be4c6be439e17ed7c20e308e19071a60e2e17047eaf826ced1958f7c4c",
    "fault.kicad_pcb": "caf79b56a35a4b374a3e42300c062253bd971f7c4f27d3912070d6c8c440c334",
}

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]


def _hole_edge_violations(image: str, case: str, root: Path) -> tuple[str, ...]:
    case_root = root / case
    case_root.mkdir()
    for source_name in (f"{case}.kicad_pcb", "board.kicad_dru", "board.kicad_pro"):
        source = FIXTURES / source_name
        expected = EXPECTED_FIXTURE_DIGESTS[source_name]
        if digest(source) != expected:
            raise ValueError(f"Synthetic NPTH edge-clearance fixture changed: {source_name}")
        target_name = "board.kicad_pcb" if source_name.endswith(".kicad_pcb") else source_name
        shutil.copyfile(source, case_root / target_name)

    report_path = root / f"{case}.drc.json"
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
            str(report_path),
            str(case_root / "board.kicad_pcb"),
        ),
        root,
        home_directory="kicad-board-only-hole-edge-clearance",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    report = read_native_pcb_drc_fixture_report(report_path)
    assert report.kicad_version == image.split(":")[1].split("@")[0]
    payload: dict[str, Any] = json.loads(report_path.read_text(encoding="utf-8"))
    return tuple(
        str(item.get("description", ""))
        for item in payload.get("violations", [])
        if isinstance(item, dict)
        and item.get("type") == "hole_clearance"
        and "mount-hole-edge-minimum" in str(item.get("description", ""))
    )


@pytest.mark.parametrize(("version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_conditional_rule_fault_and_control_match_exact_version_boundary(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    fault = _hole_edge_violations(image, "fault", tmp_path)
    control = _hole_edge_violations(image, "control", tmp_path)

    if version == "10.0.5":
        assert fault, "KiCad 10.0.5 must report the authored NPTH-to-Edge.Cuts fault"
        assert not control, control
    else:
        assert version == "10.0.0"
        assert not fault, "This version boundary is recorded as unsupported by the lint rule"
        assert not control, control
