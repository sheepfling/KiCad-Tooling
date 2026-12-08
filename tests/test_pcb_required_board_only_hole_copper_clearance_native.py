"""Exact-version native DRC tests for board-only NPTH copper clearance."""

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

RULE_ID = "pcb.required_board_only_hole_copper_clearance"
FIXTURES = (
    Path(__file__).parent / "fixtures/design_lint/pcb-required-board-only-hole-copper-clearance"
)
EXPECTED_FIXTURE_DIGESTS = {
    "board.kicad_dru": "0e1236a0468f6b82b7a8aed270376473dfd5dc5d463145f2bc8a6741e1f8492a",
    "board.kicad_pro": "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356",
    "control.kicad_pcb": "fa9276fc5a50bfeb8f9cdf1e07564033fc8a5a1233af99635e161393a6cbf26d",
    "fault_back.kicad_pcb": "2bf4605976ac1f92b5f754c0d12f390fa9bbd3e341efa6893393ff36260b4957",
    "fault_front.kicad_pcb": "bcad9362853ffedb781b612545a718fe5b2cedbadcdc7b078497abdf7268e0c2",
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


def _native_violations(
    image: str,
    source_case: str,
    output_case: str,
    root: Path,
    *,
    include_authored_rule: bool,
) -> tuple[dict[str, Any], ...]:
    case_root = root / output_case
    case_root.mkdir()
    source_names = [f"{source_case}.kicad_pcb", "board.kicad_pro"]
    if include_authored_rule:
        source_names.append("board.kicad_dru")
    for source_name in source_names:
        source = FIXTURES / source_name
        if digest(source) != EXPECTED_FIXTURE_DIGESTS[source_name]:
            raise ValueError(f"Synthetic NPTH copper-clearance fixture changed: {source_name}")
        target_name = "board.kicad_pcb" if source_name.endswith(".kicad_pcb") else source_name
        shutil.copyfile(source, case_root / target_name)

    report_path = root / f"{output_case}.drc.json"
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
        home_directory="kicad-board-only-hole-copper-clearance",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    report = read_native_pcb_drc_fixture_report(report_path)
    assert report.kicad_version == image.split(":")[1].split("@")[0]
    payload: dict[str, Any] = json.loads(report_path.read_text(encoding="utf-8"))
    return tuple(item for item in payload.get("violations", []) if isinstance(item, dict))


def _named_clearance_violations(image: str, case: str, root: Path) -> tuple[str, ...]:
    violations = _native_violations(image, case, case, root, include_authored_rule=True)
    return tuple(
        str(item.get("description", ""))
        for item in violations
        if item.get("type") == "hole_clearance"
        and "mount-hole-copper-minimum" in str(item.get("description", ""))
    )


def _default_hole_clearance_violations(image: str, case: str, root: Path) -> tuple[str, ...]:
    violations = _native_violations(
        image,
        case,
        f"{case}-default-only",
        root,
        include_authored_rule=False,
    )
    return tuple(
        str(item.get("description", ""))
        for item in violations
        if item.get("type") == "hole_clearance"
    )


@pytest.mark.parametrize(("version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_rule_catches_front_and_back_faults_and_accepts_control(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    front_fault = _named_clearance_violations(image, "fault_front", tmp_path)
    back_fault = _named_clearance_violations(image, "fault_back", tmp_path)
    control = _named_clearance_violations(image, "control", tmp_path)

    if version == "10.0.5":
        assert len(front_fault) == 1, front_fault
        assert "actual 0.4500 mm" in front_fault[0]
        assert len(back_fault) == 1, back_fault
        assert "actual 0.4500 mm" in back_fault[0]
        assert not control, control
        assert not _default_hole_clearance_violations(image, "fault_front", tmp_path)
        assert not _default_hole_clearance_violations(image, "fault_back", tmp_path)
    else:
        assert version == "10.0.0"
        assert not front_fault, "This version boundary is unsupported by the lint rule"
        assert not back_fault, "This version boundary is unsupported by the lint rule"
        assert not control, control
