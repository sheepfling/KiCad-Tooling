"""Verify no-connect placement with pinned native ERC."""

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.contract_coach import run_command
from tests.test_schematic_orphan_junctions import junction_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="schematic.orphan_junction"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_ORPHAN_JUNCTION") != "1",
        reason="requires pinned KiCad Docker images",
    ),
]


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
def test_native_orphan_junction(tmp_path: Path, version: str, image: str) -> None:
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    for case, position in (("interior", "90.17"), ("endpoint", "101.6"), ("free", "110.49")):
        directory = inputs / case
        directory.mkdir(parents=True)
        junction_fixture(directory, position=position)
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in interior endpoint free; do\n"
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
            "HOME=/tmp/no-connect",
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
    for case in ("interior", "endpoint", "free"):
        report = json.loads((outputs / f"{case}.json").read_text())
        assert report["kicad_version"] == version
        types[case] = [item["type"] for sheet in report["sheets"] for item in sheet["violations"]]
    # The isolated marker adds no native diagnostic in this fixture.
    assert types["interior"] == types["free"]
    assert types["endpoint"].count("unconnected_wire_endpoint") < types["free"].count(
        "unconnected_wire_endpoint"
    )
