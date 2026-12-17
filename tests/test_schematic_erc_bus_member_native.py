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
@pytest.mark.parametrize("check", ["net_not_bus_member", "bus_to_net_conflict"])
@pytest.mark.design_lint_rule(rule_id="schematic.core_erc_check_ignored")
@pytest.mark.design_lint_rule(rule_id="schematic.core_erc_check_warning")
def test_native_bus_member_suppression(
    tmp_path: Path, version: str, image: str, check: str
) -> None:
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == SHA256
    source = FIXTURE.read_text(encoding="utf-8")
    assert source.count('"DATA0"') == 1
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    cases = (
        ("default", "ignore", "warning", "control")
        if check == "bus_to_net_conflict"
        else ("default", "ignore", "control")
    )
    for case in cases:
        directory = inputs / case
        directory.mkdir(parents=True)
        schematic = source if case == "control" else source.replace('"DATA0"', '"OTHER"')
        if check == "bus_to_net_conflict" and case != "control":
            schematic = _direct_bus_net_source()
        (directory / "root.kicad_sch").write_text(schematic, encoding="utf-8")
        settings = (
            {"erc": {"rule_severities": {check: case}}} if case in {"ignore", "warning"} else {}
        )
        (directory / "root.kicad_pro").write_text(json.dumps(settings), encoding="utf-8")
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        'mkdir -p "$HOME"\n'
        f'test "$(kicad-cli version)" = "{version}"\n'
        f"for case in {' '.join(cases)}; do\n"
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
    for case in cases:
        for run in ("first", "repeat"):
            report = json.loads((outputs / f"{case}.{run}.json").read_text(encoding="utf-8"))
            assert report["kicad_version"] == version
            actual = sorted(
                item["severity"]
                for sheet in report["sheets"]
                for item in sheet["violations"]
                if item["type"] == check
            )
            severity = "warning" if check == "net_not_bus_member" else "error"
            expected = [severity] if case == "default" else ["warning"] if case == "warning" else []
            assert actual == expected


def _direct_bus_net_source() -> str:
    return """(kicad_sch (version 20231120) (generator "eeschema")
 (uuid "99000000-0000-4000-8000-000000000201") (paper "A4") (lib_symbols)
 (bus (pts (xy 40.64 40.64) (xy 50.80 40.64)) (stroke (width 0) (type default)) (uuid "99000000-0000-4000-8000-000000000290"))
 (bus (pts (xy 50.80 40.64) (xy 60.96 40.64)) (stroke (width 0) (type default)) (uuid "99000000-0000-4000-8000-000000000291"))
 (label "DATA[0..3]" (at 40.64 40.64 0) (effects (font (size 1.27 1.27))) (uuid "99000000-0000-4000-8000-000000000292"))
 (label "OTHER" (at 60.96 40.64 0) (effects (font (size 1.27 1.27))) (uuid "99000000-0000-4000-8000-000000000293"))
 (sheet_instances (path "/" (page "1"))))
"""
