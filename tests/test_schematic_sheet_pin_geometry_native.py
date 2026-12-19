"""Verify native ERC distinguishes a sheet pin wire gap from contact."""

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.contract_coach import run_command
from tests.test_schematic_sheet_pin_geometry import _wire

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="schematic.sheet_pin_near_wire_endpoint"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_SHEET_PIN_GEOMETRY") != "1",
        reason="requires pinned KiCad Docker images",
    ),
]


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
def test_native_sheet_pin_wire_contact(tmp_path: Path, version: str, image: str) -> None:
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    for case, endpoint in (("gap", "49.5"), ("contact", "50")):
        directory = inputs / case
        directory.mkdir(parents=True)
        _wire(directory, endpoint)
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in gap contact; do\n"
        'kicad-cli sch erc --format json --severity-all --output "/output/$case.json" "/fixtures/$case/root.kicad_sch"\n'
        "done"
    )
    argv = (
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "--network",
        "none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,size=64m",
        *user,
        "-e",
        "HOME=/tmp/sheet-pin-probe",
        "-v",
        f"{inputs}:/fixtures:ro",
        "-v",
        f"{outputs}:/output:rw",
        "--entrypoint",
        "/bin/sh",
        image,
        "-ec",
        script,
    )
    result = run_command(tmp_path, argv, timeout=600)
    assert result.returncode == 0, result.stderr or result.error
    counts: dict[str, int] = {}
    for case in ("gap", "contact"):
        report = json.loads((outputs / f"{case}.json").read_text())
        assert report["kicad_version"] == version
        counts[case] = sum(
            item["type"] == "wire_dangling"
            for sheet in report["sheets"]
            for item in sheet["violations"]
        )
    assert counts["gap"] > counts["contact"]
