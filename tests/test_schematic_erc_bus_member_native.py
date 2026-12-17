"""Verify bus-member ERC suppression against synthetic native controls."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.contract_coach import run_command
from tests.native_fixture_support import assert_native_fixture_mounts

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_ERC_PIN_MATRIX_FIXTURES") != "1",
        reason="requires pinned KiCad Docker images",
    ),
]
FIXTURE = Path(__file__).parent / "fixtures/design_lint/erc-bus-member/root.kicad_sch"
SHA256 = "fdd1f6e69ebb12dbf272526b02c924dfda4cbcc250d94d59456e7827c759cadc"


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
@pytest.mark.design_lint_rule(rule_id="schematic.core_erc_check_ignored")
def test_native_bus_member_suppression(tmp_path: Path, version: str, image: str) -> None:
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == SHA256
    source = FIXTURE.read_text(encoding="utf-8")
    assert source.count('"DATA0"') == 1
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    for case in ("default", "ignore", "control"):
        directory = inputs / case
        directory.mkdir(parents=True)
        schematic = source if case == "control" else source.replace('"DATA0"', '"OTHER"')
        (directory / "root.kicad_sch").write_text(schematic, encoding="utf-8")
        settings = (
            {"erc": {"rule_severities": {"net_not_bus_member": "ignore"}}}
            if case == "ignore"
            else {}
        )
        (directory / "root.kicad_pro").write_text(json.dumps(settings), encoding="utf-8")
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        'mkdir -p "$HOME"\n'
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in default ignore control; do\n"
        "  for run in first repeat; do\n"
        "    kicad-cli sch erc --format json --severity-all "
        '--output "/output/$case.$run.json" "/fixtures/$case/root.kicad_sch"\n'
        "  done\n"
        "done\n"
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
        "HOME=/tmp/erc-bus",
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
    command = run_command(tmp_path, argv, timeout=600)
    (tmp_path / "native.command.json").write_text(command.model_dump_json(), encoding="utf-8")
    assert command.returncode == 0, command.stderr or command.error
    assert_native_fixture_mounts(tmp_path, "native.command.json")
    for case in ("default", "ignore", "control"):
        for run in ("first", "repeat"):
            report = json.loads((outputs / f"{case}.{run}.json").read_text(encoding="utf-8"))
            assert report["kicad_version"] == version
            actual = sorted(
                item["severity"]
                for sheet in report["sheets"]
                for item in sheet["violations"]
                if item["type"] == "net_not_bus_member"
            )
            assert actual == (["warning"] if case == "default" else [])
