"""Verify native ERC names for coincident source labels."""

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.contract_coach import run_command
from tests.test_schematic_label_anchor_collisions import label_collision_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="schematic.label_anchor_name_collision"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_LABEL_COLLISION") != "1",
        reason="requires pinned KiCad Docker images",
    ),
]


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
def test_native_label_anchor_collision(tmp_path: Path, version: str, image: str) -> None:
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    for case in ("collision", "distinct"):
        directory = inputs / case
        directory.mkdir(parents=True)
        label_collision_fixture(directory, separate=case == "distinct")
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in collision distinct; do\n"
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
            "HOME=/tmp/label-collision",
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
    types: dict[str, list[str]] = {}
    for case in ("collision", "distinct"):
        report = json.loads((outputs / f"{case}.json").read_text())
        assert report["kicad_version"] == version
        types[case] = [item["type"] for sheet in report["sheets"] for item in sheet["violations"]]
    assert "multiple_net_names" in types["collision"]
    # Separate anchors can still be connected by the same wire.
    assert "multiple_net_names" in types["distinct"]
