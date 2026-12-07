"""Exact-version native exports for contextual serial COM review."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_serial_com_power_symbol import (
    SERIAL_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS,
    serial_com_global_power_symbol_fixture_lane,
)
from kicad_tooling.ci_hosted_support import HostedLog
from tests.native_fixture_support import assert_native_fixture_mounts

RULE_ID = "bus.serial_signal_on_named_rail"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

PROJECT_TOOLCHAINS = tuple(
    pytest.param(version, image, id=f"kicad-{version}")
    for version, image in SERIAL_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS
)


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_SERIAL_COM_POWER_SYMBOL_FIXTURES") != "1",
    reason="native serial COM fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(("version", "image"), PROJECT_TOOLCHAINS)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_serial_com_power_symbol_fault_and_control_repeat(
    tmp_path: Path, version: str, image: str
) -> None:
    log = HostedLog(tmp_path, f"native-serial-com-power-symbol-{version}")
    serial_com_global_power_symbol_fixture_lane(
        tmp_path,
        version=version,
        image=image,
        log=log,
    )
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("serial-com-global-power-symbol-fixture/")
    }

    assert set(results) == {
        "serial-com-global-power-symbol-fixture/native-export",
        "serial-com-global-power-symbol-fixture/control",
        "serial-com-global-power-symbol-fixture/fault",
    }
    fault = results["serial-com-global-power-symbol-fixture/fault"]
    control = results["serial-com-global-power-symbol-fixture/control"]
    assert fault["subjects"] == "U1.1: USART1_TX on return-like net COM"
    assert control["subjects"] == "none"
    native_export = results["serial-com-global-power-symbol-fixture/native-export"]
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
