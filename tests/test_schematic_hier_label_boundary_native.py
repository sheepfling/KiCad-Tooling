"""Confirm native ERC observes the synthetic hierarchical boundary mismatch."""

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.contract_coach import run_command
from tests.test_schematic_hierarchical_labels import _sources

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="schematic.hierarchical_label_mismatch"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_HIER_LABEL_BOUNDARY") != "1",
        reason="requires pinned KiCad Docker images",
    ),
]


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
def test_native_hierarchical_label_boundary(tmp_path: Path, version: str, image: str) -> None:
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    for case in ("fault", "control"):
        directory = inputs / case
        directory.mkdir(parents=True)
        _sources(directory, fault=case == "fault")
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in fault control; do\n"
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
        "HOME=/tmp/hier-probe",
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
    for case in ("fault", "control"):
        report = json.loads((outputs / f"{case}.json").read_text())
        assert report["kicad_version"] == version
        violations = [
            item
            for sheet in report["sheets"]
            for item in sheet["violations"]
            if item["type"] == "hier_label_mismatch"
        ]
        assert bool(violations) == (case == "fault")
