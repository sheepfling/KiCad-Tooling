"""Verify pin-matrix settings against pinned KiCad ERC execution."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.contract_coach import run_command
from kicad_tooling.hwrepo.schematic_erc_pin_matrix import core_pin_matrix_relaxations
from tests.native_fixture_support import assert_native_fixture_mounts

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]
FIXTURES = Path(__file__).parent / "fixtures/design_lint/erc-pin-matrix"
SOURCE_HASHES = {
    "conflict.kicad_sch": "365b2b2176c5af320156d4d79e369c3f6249ecb68b94832b908a41aaae716469",
    "default.kicad_pro": "24544a64370851efc1f8c151d289d8f07742792eb3bb64f2ee827ce46bef5f67",
    "relaxed.kicad_pro": "271a3e79643f1d228d98e3ec6525d1dcb3548ba9aee0840c75948b68215c8acc",
}


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_ERC_PIN_MATRIX_FIXTURES") != "1",
    reason="requires pinned KiCad Docker images",
)
@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
@pytest.mark.design_lint_rule(rule_id="schematic.core_pin_conflict_relaxed")
def test_native_matrix_conflict_and_relaxation(tmp_path: Path, version: str, image: str) -> None:
    assert {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in SOURCE_HASHES
    } == SOURCE_HASHES
    inputs = tmp_path / "inputs"
    outputs = tmp_path / "outputs"
    outputs.mkdir()
    for case in ("default", "relaxed", "ignored", "warning"):
        directory = inputs / case
        directory.mkdir(parents=True)
        shutil.copyfile(FIXTURES / "conflict.kicad_sch", directory / "conflict.kicad_sch")
        project = directory / "conflict.kicad_pro"
        if case in {"ignored", "warning"}:
            settings = json.loads((FIXTURES / "default.kicad_pro").read_text(encoding="utf-8"))
            settings["erc"].setdefault("rule_severities", {})["pin_to_pin"] = (
                "ignore" if case == "ignored" else "warning"
            )
            project.write_text(json.dumps(settings), encoding="utf-8")
        else:
            shutil.copyfile(FIXTURES / f"{case}.kicad_pro", project)
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        'mkdir -p "$HOME"\n'
        f'test "$(kicad-cli version)" = "{version}"\n'
        "for case in default relaxed ignored warning; do\n"
        "  for run in first repeat; do\n"
        "    kicad-cli sch erc --format json --severity-all "
        '--output "/output/$case.$run.json" "/fixtures/$case/conflict.kicad_sch"\n'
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
        "HOME=/tmp/erc-matrix",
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
    receipt = tmp_path / "native.command.json"
    receipt.write_text(command.model_dump_json(), encoding="utf-8")
    assert command.returncode == 0, command.stderr or command.error
    assert_native_fixture_mounts(tmp_path, receipt.name)
    for case in ("default", "relaxed", "ignored", "warning"):
        reports = [
            json.loads((outputs / f"{case}.{run}.json").read_text()) for run in ("first", "repeat")
        ]
        assert all(report["kicad_version"] == version for report in reports)
        types = [
            sorted(v["type"] for sheet in report["sheets"] for v in sheet["violations"])
            for report in reports
        ]
        assert types[0] == types[1]
        assert ("pin_to_pin" in types[0]) == (case in {"default", "warning"})
        if case == "warning":
            assert all(
                violation["severity"] == "error"
                for sheet in reports[0]["sheets"]
                for violation in sheet["violations"]
                if violation["type"] == "pin_to_pin"
            )
        document = (inputs / case / "conflict.kicad_pro").read_text(encoding="utf-8")
        assert (("output", "output", 0, 0) in core_pin_matrix_relaxations(document)) == (
            case == "relaxed"
        )


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_ERC_PIN_MATRIX_FIXTURES") != "1",
    reason="requires pinned KiCad Docker images",
)
@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
@pytest.mark.parametrize(
    "check",
    [
        "no_connect_connected",
        "unconnected_wire_endpoint",
        "label_dangling",
        "no_connect_dangling",
        "multiple_net_names",
        "wire_dangling",
        "unresolved_variable",
        "ground_pin_not_ground",
    ],
)
@pytest.mark.design_lint_rule(rule_id="schematic.core_erc_check_ignored")
def test_native_erc_severity_settings(tmp_path: Path, version: str, image: str, check: str) -> None:
    assert {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in SOURCE_HASHES
    } == SOURCE_HASHES
    inputs = tmp_path / "inputs"
    outputs = tmp_path / "outputs"
    outputs.mkdir()
    schematic = (FIXTURES / "conflict.kicad_sch").read_text(encoding="utf-8")
    assert schematic.count("(pin output line") == 1
    if check == "no_connect_connected":
        schematic = schematic.replace("(pin output line", "(pin no_connect line")
        expected = ["warning", "warning"]
    elif check == "unconnected_wire_endpoint":
        start = schematic.index('  (label "CAN1_RX"')
        end = schematic.index("  (wire ", start)
        schematic = schematic[:start] + schematic[end:]
        expected = ["warning"]
    elif check == "label_dangling":
        original = '(label "CAN1_RX" (at 50.80 60.96 0)'
        assert schematic.count(original) == 1
        schematic = schematic.replace(original, '(label "CAN1_RX" (at 40.64 50.80 0)')
        expected = ["error"]
    elif check == "no_connect_dangling":
        assert schematic.count("  (sheet_instances") == 1
        schematic = schematic.replace(
            "  (sheet_instances",
            '  (no_connect (at 40.64 50.80) (uuid "99000000-0000-4000-8000-000000000299"))\n'
            "  (sheet_instances",
        )
        expected = ["warning"]
    elif check == "multiple_net_names":
        assert schematic.count("  (sheet_instances") == 1
        schematic = schematic.replace(
            "  (sheet_instances",
            '  (label "OTHER_TX" (at 50.80 66.04 0) (effects (font (size 1.27 1.27)) '
            '(justify left bottom)) (uuid "99000000-0000-4000-8000-000000000299"))\n'
            "  (sheet_instances",
        )
        expected = ["warning"]
    elif check == "wire_dangling":
        assert schematic.count("  (sheet_instances") == 1
        schematic = schematic.replace(
            "  (sheet_instances",
            "  (wire (pts (xy 40.64 50.80) (xy 48.26 50.80)) (stroke (width 0) (type default)) "
            '(uuid "99000000-0000-4000-8000-000000000299"))\n'
            "  (sheet_instances",
        )
        expected = ["error"]
    elif check == "unresolved_variable":
        assert schematic.count("  (sheet_instances") == 1
        schematic = schematic.replace(
            "  (sheet_instances",
            '  (text "${MISSING_VALUE}" (at 40.64 50.80 0) (effects (font (size 1.27 1.27))) '
            '(uuid "99000000-0000-4000-8000-000000000299"))\n'
            "  (sheet_instances",
        )
        expected = ["error"]
    else:
        schematic = (
            schematic.replace("(pin output line", "(pin power_in line")
            .replace("(pin passive line", "(pin power_in line")
            .replace('(name "CAN1_TX"', '(name "GND"')
            .replace('(name "CAN1_RX"', '(name "GND"')
            .replace('(label "CAN1_RX"', '(label "GND"')
            .replace('(label "CAN2_RX"', '(label "GND"')
        )
        expected = ["warning", "warning"]
    cases = (
        ("default", "ignored", "warning")
        if check in {"label_dangling", "wire_dangling", "unresolved_variable"}
        else ("default", "ignored", "control")
        if check == "ground_pin_not_ground"
        else ("default", "ignored")
    )
    for case in cases:
        directory = inputs / case
        directory.mkdir(parents=True)
        source = schematic.replace('"CAN_TX_SHARED"', '"GND"') if case == "control" else schematic
        (directory / "conflict.kicad_sch").write_text(source, encoding="utf-8")
        settings = json.loads((FIXTURES / "default.kicad_pro").read_text(encoding="utf-8"))
        if case == "ignored":
            settings["erc"].setdefault("rule_severities", {})[check] = "ignore"
        elif case == "warning":
            settings["erc"].setdefault("rule_severities", {})[check] = "warning"
        (directory / "conflict.kicad_pro").write_text(json.dumps(settings), encoding="utf-8")
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if os.name != "nt" else ()
    script = (
        'mkdir -p "$HOME"\n'
        f'test "$(kicad-cli version)" = "{version}"\n'
        f"for case in {' '.join(cases)}; do\n"
        "  for run in first repeat; do\n"
        "    kicad-cli sch erc --format json --severity-all "
        '--output "/output/$case.$run.json" "/fixtures/$case/conflict.kicad_sch"\n'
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
        "HOME=/tmp/erc-matrix",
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
    receipt = tmp_path / "native.command.json"
    receipt.write_text(command.model_dump_json(), encoding="utf-8")
    assert command.returncode == 0, command.stderr or command.error
    assert_native_fixture_mounts(tmp_path, receipt.name)
    for case in cases:
        reports = [
            json.loads((outputs / f"{case}.{run}.json").read_text()) for run in ("first", "repeat")
        ]
        assert all(report["kicad_version"] == version for report in reports)
        violations = [
            sorted(
                v["severity"]
                for sheet in report["sheets"]
                for v in sheet["violations"]
                if v["type"] == check
            )
            for report in reports
        ]
        expected_severities = (
            expected if case == "default" else ["warning"] if case == "warning" else []
        )
        assert violations[0] == violations[1] == expected_severities
