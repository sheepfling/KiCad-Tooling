"""Exact-version native exports for CAN named-rail review fixtures."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_can_com_power_symbol import (
    CAN_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS,
    can_com_global_power_symbol_fixture_lane,
)
from kicad_tooling.ci_hosted_can_signal_named_rail import (
    CAN_SIGNAL_NAMED_RAIL_TOOLCHAINS,
    can_module_signal_named_rail_fixture_lane,
    can_signal_named_rail_fixture_lane,
)
from kicad_tooling.ci_hosted_support import HostedLog
from tests.native_fixture_support import assert_native_fixture_mounts

RULE_ID = "bus.can_signal_on_named_rail"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

PROJECT_TOOLCHAINS = tuple(
    pytest.param(version, image, id=f"kicad-{version}")
    for version, image in CAN_SIGNAL_NAMED_RAIL_TOOLCHAINS
)


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CAN_SIGNAL_NAMED_RAIL_FIXTURES") != "1",
    reason="native CAN named-rail fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(("version", "image"), PROJECT_TOOLCHAINS)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_can_signal_named_rail_fault_and_control_repeat(
    tmp_path: Path, version: str, image: str
) -> None:

    root = tmp_path
    log = HostedLog(root, f"native-can-signal-named-rail-{version}")
    can_signal_named_rail_fixture_lane(root, version=version, image=image, log=log)
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("can-signal-named-rail-fixture/")
    }

    assert set(results) == {
        "can-signal-named-rail-fixture/native-export",
        "can-signal-named-rail-fixture/control",
        "can-signal-named-rail-fixture/fault",
    }
    fault = results["can-signal-named-rail-fixture/fault"]
    control = results["can-signal-named-rail-fixture/control"]
    assert fault["subjects"] == (
        "J1.1: CAN2_TX on return-like net GND;U1.1: CAN1_TX on return-like net GND"
    )
    assert control["subjects"] == "none"
    assert fault["lint_status"] == "REVIEW"
    native_export = results["can-signal-named-rail-fixture/native-export"]
    assert_native_fixture_mounts(root, native_export["command_receipt"])
    for result in (fault, control):
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert re.fullmatch(r"[0-9a-f]{64}", result["source_sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", result["normalized_netlist_sha256"])


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CAN_SIGNAL_NAMED_RAIL_FIXTURES") != "1",
    reason="native CAN named-rail fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(("version", "image"), PROJECT_TOOLCHAINS)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_can_module_generic_data_fault_and_control_repeat(
    tmp_path: Path, version: str, image: str
) -> None:
    root = tmp_path
    log = HostedLog(root, f"native-can-module-signal-named-rail-{version}")
    can_module_signal_named_rail_fixture_lane(root, version=version, image=image, log=log)
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("can-module-signal-named-rail-fixture/")
    }

    assert set(results) == {
        "can-module-signal-named-rail-fixture/native-export",
        "can-module-signal-named-rail-fixture/control",
        "can-module-signal-named-rail-fixture/fault",
    }
    fault = results["can-module-signal-named-rail-fixture/fault"]
    control = results["can-module-signal-named-rail-fixture/control"]
    assert fault["subjects"] == (
        "J1.1: TXD on return-like net GND;J1.2: RXD on supply-like net +3V3"
    )
    assert control["subjects"] == "none"
    assert fault["lint_status"] == "REVIEW"
    native_export = results["can-module-signal-named-rail-fixture/native-export"]
    assert_native_fixture_mounts(root, native_export["command_receipt"])
    for result in (fault, control):
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert re.fullmatch(r"[0-9a-f]{64}", result["source_sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", result["normalized_netlist_sha256"])


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CAN_SIGNAL_NAMED_RAIL_FIXTURES") != "1",
    reason="native CAN named-rail fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(
    ("version", "image"),
    tuple(
        pytest.param(version, image, id=f"kicad-{version}")
        for version, image in CAN_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS
    ),
)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_can_com_global_power_symbol_fault_and_control_repeat(
    tmp_path: Path, version: str, image: str
) -> None:
    log = HostedLog(tmp_path, f"native-can-com-global-power-symbol-{version}")
    can_com_global_power_symbol_fixture_lane(tmp_path, version=version, image=image, log=log)
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("can-com-global-power-symbol-fixture/")
    }

    assert set(results) == {
        "can-com-global-power-symbol-fixture/native-export",
        "can-com-global-power-symbol-fixture/control",
        "can-com-global-power-symbol-fixture/fault",
    }
    fault = results["can-com-global-power-symbol-fixture/fault"]
    control = results["can-com-global-power-symbol-fixture/control"]
    assert fault["subjects"] == "U1.1: CAN1_TX on return-like net COM"
    assert control["subjects"] == "none"
    native_export = results["can-com-global-power-symbol-fixture/native-export"]
    assert_native_fixture_mounts(tmp_path, native_export["command_receipt"])
    for result in (fault, control):
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["erc_errors"] == "none"
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert re.fullmatch(r"[0-9a-f]{64}", result["source_sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", result["normalized_netlist_sha256"])
