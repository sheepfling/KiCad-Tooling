"""Compare native ERC for synthetic label interior and endpoint placements."""

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.contract_coach import run_command
from tests.test_schematic_label_interior import label_interior_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="schematic.label_on_wire_interior"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_LABEL_INTERIOR") != "1",
        reason="requires pinned KiCad Docker images",
    ),
]


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
def test_native_label_interior(tmp_path: Path, version: str, image: str) -> None:
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    for case in ("interior", "endpoint", "junction"):
        directory = inputs / case
        directory.mkdir(parents=True)
        label_interior_fixture(directory, endpoint=case == "endpoint", junction=case == "junction")
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in interior endpoint junction; do\n"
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
            "HOME=/tmp/label-interior",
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
    counts: dict[str, int] = {}
    for case in ("interior", "endpoint", "junction"):
        report = json.loads((outputs / f"{case}.json").read_text())
        assert report["kicad_version"] == version
        counts[case] = sum(
            item["type"] == "unconnected_wire_endpoint"
            for sheet in report["sheets"]
            for item in sheet["violations"]
        )
    assert counts["interior"] == counts["junction"] == 2
    assert counts["endpoint"] == 1
