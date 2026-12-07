"""Digest-pinned native exports for SWD signal named-rail fault/control fixtures."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.ci_hosted_swd_com_power_symbol import (
    SWD_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS,
    swd_com_global_power_symbol_fixture_lane,
)
from kicad_tooling.ci_hosted_swd_signal_named_rail import (
    SWD_SIGNAL_NAMED_RAIL_TOOLCHAINS,
    swd_signal_named_rail_fixture_lane,
)
from tests.native_fixture_support import assert_native_fixture_mounts

RULE_ID = "bus.swd_signal_on_named_rail"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

PROJECT_TOOLCHAINS = tuple(
    pytest.param(version, image, id=f"kicad-{version}")
    for version, image in SWD_SIGNAL_NAMED_RAIL_TOOLCHAINS
)


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_SWD_SIGNAL_NAMED_RAIL_FIXTURES") != "1",
    reason="native SWD named-rail fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(("version", "image"), PROJECT_TOOLCHAINS)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_swd_signal_named_rail_fault_and_control_repeat(
    tmp_path: Path, version: str, image: str
) -> None:
    log = HostedLog(tmp_path, f"native-swd-signal-named-rail-{version}")
    swd_signal_named_rail_fixture_lane(tmp_path, version=version, image=image, log=log)
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("swd-signal-named-rail-fixture/")
    }

    assert set(results) == {
        "swd-signal-named-rail-fixture/native-export",
        "swd-signal-named-rail-fixture/control",
        "swd-signal-named-rail-fixture/fault",
    }
    native_export = results["swd-signal-named-rail-fixture/native-export"]
    assert_native_fixture_mounts(tmp_path, native_export["command_receipt"])
    assert tuple(results["swd-signal-named-rail-fixture/fault"]["subjects"].split(";")) == (
        "U1.1: SYS_JTMS-SWDIO on return-like net GND",
        "U1.3: SWO on supply-like net +3V3",
        "U1.4: nRESET on supply-like net +5V",
    )
    assert results["swd-signal-named-rail-fixture/control"]["subjects"] == "none"
    for case in ("fault", "control"):
        result = results[f"swd-signal-named-rail-fixture/{case}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["erc_errors"] == "none"
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert re.fullmatch(r"[0-9a-f]{64}", result["source_sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", result["normalized_netlist_sha256"])


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_SWD_SIGNAL_NAMED_RAIL_FIXTURES") != "1",
    reason="native SWD named-rail fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(
    ("version", "image"),
    tuple(
        pytest.param(version, image, id=f"kicad-{version}")
        for version, image in SWD_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS
    ),
)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_swd_com_global_power_symbol_fault_and_control_repeat(
    tmp_path: Path, version: str, image: str
) -> None:
    log = HostedLog(tmp_path, f"native-swd-com-global-power-symbol-{version}")
    swd_com_global_power_symbol_fixture_lane(tmp_path, version=version, image=image, log=log)
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("swd-com-global-power-symbol-fixture/")
    }

    assert set(results) == {
        "swd-com-global-power-symbol-fixture/native-export",
        "swd-com-global-power-symbol-fixture/control",
        "swd-com-global-power-symbol-fixture/fault",
    }
    fault = results["swd-com-global-power-symbol-fixture/fault"]
    control = results["swd-com-global-power-symbol-fixture/control"]
    assert fault["subjects"] == "U1.1: SYS_JTMS-SWDIO on return-like net COM"
    assert control["subjects"] == "none"
    native_export = results["swd-com-global-power-symbol-fixture/native-export"]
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
