"""Exact-version native DRC response to the configured via-diameter minimum."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.via_diameter_minimum_underconfigured"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-via-diameter-minimum"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_VIA_DIAMETER_MINIMUM_FIXTURES") != "1",
        reason="native via diameter fixtures run in the digest-pinned package acceptance lane",
    ),
]


def _run_drc(
    image: str,
    board_case: str,
    settings_case: str,
    root: Path,
    run_name: str,
    *,
    severity_all: bool = True,
) -> tuple[str, ...]:
    case_root = root / run_name
    case_root.mkdir()
    shutil.copyfile(FIXTURES / f"{board_case}.kicad_pcb", case_root / "board.kicad_pcb")
    shutil.copyfile(FIXTURES / f"{settings_case}.kicad_pro", case_root / "board.kicad_pro")
    report = root / f"{run_name}.drc.json"
    arguments = ["kicad-cli", "pcb", "drc", "--format", "json"]
    if severity_all:
        arguments.append("--severity-all")
    arguments.extend(
        (
            "--exit-code-violations",
            "--output",
            str(report),
            str(case_root / "board.kicad_pcb"),
        )
    )
    command = execute_kicad_cli(
        image,
        tuple(arguments),
        root,
        home_directory="kicad-pcb-via-diameter-minimum",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    observed = read_native_pcb_drc_fixture_report(report)
    assert observed.kicad_version == image.split(":")[1].split("@")[0]
    return observed.violation_types


@pytest.mark.parametrize(("kicad_version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_drc_enforces_via_diameter_minimum_and_exact_boundary(
    tmp_path: Path,
    kicad_version: str,
    image: str,
) -> None:
    enforced_fault = _run_drc(image, "fault", "enforced", tmp_path, "enforced-fault")
    exact_boundary = _run_drc(image, "control", "enforced", tmp_path, "exact-boundary")
    underconfigured_fault = _run_drc(
        image, "fault", "underconfigured", tmp_path, "underconfigured-fault"
    )

    assert "via_diameter" in enforced_fault, (kicad_version, enforced_fault)
    assert "via_diameter" not in exact_boundary, (kicad_version, exact_boundary)
    assert "via_diameter" not in underconfigured_fault, (kicad_version, underconfigured_fault)


@pytest.mark.parametrize(("kicad_version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_via_diameter_check_defaults_to_error(
    tmp_path: Path,
    kicad_version: str,
    image: str,
) -> None:
    violations = _run_drc(
        image,
        "fault",
        "default",
        tmp_path,
        "default-severity",
        severity_all=False,
    )
    report = json.loads((tmp_path / "default-severity.drc.json").read_text(encoding="utf-8"))
    via_severities = tuple(
        item["severity"] for item in report["violations"] if item.get("type") == "via_diameter"
    )

    assert "via_diameter" in violations, (kicad_version, violations)
    assert via_severities == ("error",), (kicad_version, via_severities)
