"""Measure global severity precedence for native clearance constraints."""

import json
import os
import shutil
from pathlib import Path

import pytest

from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

CASES = (
    (
        "pcb.creepage_rule_underconfigured",
        "pcb-creepage-rule",
        "creepage",
        "creepage",
        "KICAD_RUN_NATIVE_PCB_CREEPAGE_RULE_FIXTURES",
    ),
    (
        "pcb.physical_clearance_rule_underconfigured",
        "pcb-physical-clearance-rule",
        "physical_clearance",
        "clearance",
        "KICAD_RUN_NATIVE_PCB_PHYSICAL_CLEARANCE_RULE_FIXTURES",
    ),
    (
        "pcb.physical_hole_clearance_rule_underconfigured",
        "pcb-physical-hole-clearance-rule",
        "physical_hole_clearance",
        "hole_clearance",
        "KICAD_RUN_NATIVE_PCB_PHYSICAL_HOLE_RULE_FIXTURES",
    ),
)
FIXTURES = Path(__file__).parent / "fixtures/design_lint"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]


@pytest.mark.parametrize(
    ("rule_id", "fixture", "constraint", "diagnostic", "switch"),
    [
        pytest.param(
            *case,
            marks=[
                pytest.mark.design_lint_rule(rule_id=case[0]),
                pytest.mark.skipif(
                    os.environ.get(case[4]) != "1", reason="Requires pinned native clearance lane"
                ),
            ],
        )
        for case in CASES
    ],
)
@pytest.mark.parametrize(("version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_clearance_global_severity_precedence(
    tmp_path: Path,
    rule_id: str,
    fixture: str,
    constraint: str,
    diagnostic: str,
    switch: str,
    version: str,
    image: str,
) -> None:
    del rule_id, constraint, switch
    observed = {}
    for severity in ("error", "warning", "ignore"):
        directory = tmp_path / severity
        directory.mkdir()
        source = FIXTURES / fixture
        shutil.copyfile(source / "board.kicad_pcb", directory / "board.kicad_pcb")
        shutil.copyfile(source / "fault.kicad_dru", directory / "board.kicad_dru")
        project = json.loads((source / "board.kicad_pro").read_text())
        project["board"]["design_settings"]["rule_severities"] = {diagnostic: severity}
        (directory / "board.kicad_pro").write_text(json.dumps(project))
        report = directory / "drc.json"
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
            tmp_path,
            home_directory="kicad-clearance-severity",
        )
        assert command.error is None and command.returncode in {0, 5}
        payload = json.loads(report.read_text())
        assert payload["kicad_version"] == version
        observed[severity] = {
            row["severity"] for row in payload["violations"] if row["type"] == diagnostic
        }
    # Explicit custom-rule severity overrides global warning, while a globally
    # ignored diagnostic suppresses the check on both pinned versions.
    assert observed == {"error": {"error"}, "warning": {"error"}, "ignore": set()}


@pytest.mark.parametrize(
    ("fixture", "constraint", "diagnostic", "switch"),
    [
        pytest.param(
            case[1],
            case[2],
            case[3],
            case[4],
            marks=[
                pytest.mark.design_lint_rule(rule_id=case[0]),
                pytest.mark.skipif(
                    os.environ.get(case[4]) != "1", reason="Requires pinned native clearance lane"
                ),
            ],
        )
        for case in CASES
    ],
)
@pytest.mark.parametrize(("version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_clearance_large_minimum(
    tmp_path: Path,
    fixture: str,
    constraint: str,
    diagnostic: str,
    switch: str,
    version: str,
    image: str,
) -> None:
    del switch
    source = FIXTURES / fixture
    for filename in ("board.kicad_pcb", "board.kicad_pro"):
        shutil.copyfile(source / filename, tmp_path / filename)
    (tmp_path / "board.kicad_dru").write_text(
        f'(version 1) (rule "LARGE" (severity error) (constraint {constraint} (min 600mm)))'
    )
    report = tmp_path / "drc.json"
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
            str(tmp_path / "board.kicad_pcb"),
        ),
        tmp_path,
        home_directory="kicad-clearance-large",
    )
    assert command.error is None and command.returncode in {0, 5}
    payload = json.loads(report.read_text())
    assert payload["kicad_version"] == version
    descriptions = tuple(
        row["description"] for row in payload["violations"] if row["type"] == diagnostic
    )
    expected = "600.0000 mm" if constraint == "creepage" else "500.0000 mm"
    assert descriptions and all(expected in description for description in descriptions)
