"""Verify hierarchical label mismatch severity using synthetic native sheets."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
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
FIXTURES = Path(__file__).parent / "fixtures/design_lint/erc-hier-label"
HASHES = {
    "root.kicad_sch": "2194c64ee3cc3efe11a80686bd6f67eec69738b15729259e9ab570527fe54e2b",
    "channel.kicad_sch": "c8dba2e1fcd1d0f6d304aff3d606e91602c060d8bcaedc67bc1c1bdab78043ad",
}


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
@pytest.mark.design_lint_rule(rule_id="schematic.core_erc_check_ignored")
@pytest.mark.design_lint_rule(rule_id="schematic.core_erc_check_warning")
def test_native_hierarchical_label_severity(tmp_path: Path, version: str, image: str) -> None:
    assert {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in HASHES
    } == HASHES
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    outputs.mkdir()
    for case in ("default", "ignore", "warning", "control"):
        directory = inputs / case
        directory.mkdir(parents=True)
        shutil.copyfile(FIXTURES / "root.kicad_sch", directory / "root.kicad_sch")
        child = (FIXTURES / "channel.kicad_sch").read_text(encoding="utf-8")
        assert child.count('"SIGNAL"') == 1
        if case != "control":
            child = child.replace('"SIGNAL"', '"OTHER"')
        (directory / "channel.kicad_sch").write_text(child, encoding="utf-8")
        settings = (
            {"erc": {"rule_severities": {"hier_label_mismatch": case}}}
            if case in {"ignore", "warning"}
            else {}
        )
        (directory / "root.kicad_pro").write_text(json.dumps(settings), encoding="utf-8")
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        'mkdir -p "$HOME"\n'
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in default ignore warning control; do\n"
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
        "HOME=/tmp/erc-hier",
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
    for case in ("default", "ignore", "warning", "control"):
        expected = (
            ["error", "error"]
            if case == "default"
            else ["warning", "warning"]
            if case == "warning"
            else []
        )
        for run in ("first", "repeat"):
            report = json.loads((outputs / f"{case}.{run}.json").read_text(encoding="utf-8"))
            assert report["kicad_version"] == version
            actual = sorted(
                item["severity"]
                for sheet in report["sheets"]
                for item in sheet["violations"]
                if item["type"] == "hier_label_mismatch"
            )
            assert actual == expected
