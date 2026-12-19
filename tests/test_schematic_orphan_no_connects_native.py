"""Verify orphan no-connect placement with pinned native ERC."""

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.contract_coach import run_command
from tests.test_schematic_orphan_no_connects import orphan_no_connect_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="schematic.orphan_no_connect"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_ORPHAN_NO_CONNECT") != "1",
        reason="requires pinned KiCad Docker images",
    ),
]


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
def test_native_orphan_no_connect(tmp_path: Path, version: str, image: str) -> None:
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    for case, position in (("pin", "50.8 104.14"), ("wire", "46 101.6"), ("free", "110.49 110.49")):
        directory = inputs / case
        directory.mkdir(parents=True)
        orphan_no_connect_fixture(directory, position=position)
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in pin wire free; do\n"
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
    for case in ("pin", "wire", "free"):
        report = json.loads((outputs / f"{case}.json").read_text())
        assert report["kicad_version"] == version
        types[case] = [item["type"] for sheet in report["sheets"] for item in sheet["violations"]]
    assert "no_connect_dangling" not in types["pin"]
    assert "no_connect_dangling" in types["wire"]
    assert "no_connect_dangling" in types["free"]
