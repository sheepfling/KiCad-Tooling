"""Verify degenerate segment placement with pinned native ERC."""

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.contract_coach import run_command
from tests.test_schematic_degenerate_segments import degenerate_segment_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="schematic.degenerate_segment"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_DEGENERATE_SEGMENT") != "1",
        reason="requires pinned KiCad Docker images",
    ),
]


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
def test_native_degenerate_segment(tmp_path: Path, version: str, image: str) -> None:
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    for kind in ("wire", "bus"):
        for case, end in (("zero", "50.8 101.6"), ("normal", "43.18 101.6")):
            directory = inputs / f"{kind}-{case}"
            directory.mkdir(parents=True)
            degenerate_segment_fixture(directory, kind=kind, end=end)
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in wire-zero wire-normal bus-zero bus-normal; do\n"
        'kicad-cli sch erc --format json --severity-all --output "/output/$case.json" "/fixtures/$case/root.kicad_sch"\n'
        "done"
    )
    result = run_command(
        tmp_path,
        (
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
            "HOME=/tmp/label",
            "-v",
            f"{inputs}:/fixtures:ro",
            "-v",
            f"{outputs}:/output:rw",
            "--entrypoint",
            "/bin/sh",
            image,
            "-ec",
            script,
        ),
        timeout=600,
    )
    assert result.returncode == 0, result.stderr or result.error
    for kind in ("wire", "bus"):
        for case in ("zero", "normal"):
            report = json.loads((outputs / f"{kind}-{case}.json").read_text())
            assert report["kicad_version"] == version
            assert report["sheets"]
