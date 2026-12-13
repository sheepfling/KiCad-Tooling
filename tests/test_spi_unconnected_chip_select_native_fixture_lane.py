"""Exact-version native acceptance for an open SPI chip-select review."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_spi_native import SPI_NATIVE_TOOLCHAINS
from tests.native_fixture_support import assert_native_fixture_mounts

RULE_ID = "bus.spi_unconnected_chip_select"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_SPI_UNCONNECTED_CHIP_SELECT_FIXTURES") != "1",
    reason="native SPI chip-select fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(
    ("version", "image"),
    tuple(
        pytest.param(version, image, id=f"kicad-{version}")
        for version, image in SPI_NATIVE_TOOLCHAINS
    ),
)
def test_native_open_spi_chip_select_fault_and_active_control(
    tmp_path: Path, version: str, image: str
) -> None:
    from kicad_tooling.ci_hosted import HostedLog, spi_unconnected_chip_select_fixture_lane

    log = HostedLog(tmp_path, f"native-spi-unconnected-chip-select-{version}")
    spi_unconnected_chip_select_fixture_lane(tmp_path, version=version, image=image, log=log)
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("spi-unconnected-chip-select-fixture/")
    }
    assert set(results) == {
        "spi-unconnected-chip-select-fixture/native-export",
        "spi-unconnected-chip-select-fixture/control",
        "spi-unconnected-chip-select-fixture/fault",
    }
    native = results["spi-unconnected-chip-select-fixture/native-export"]
    assert native["status"] == "PASS"
    assert native["kicad_version"] == version
    assert native["image"] == image
    assert_native_fixture_mounts(tmp_path, native["command_receipt"])
    control = results["spi-unconnected-chip-select-fixture/control"]
    fault = results["spi-unconnected-chip-select-fixture/fault"]
    assert control["subjects"] == "none"
    assert fault["subjects"] == "U1.1: NSS"
    assert fault["erc_errors"] == "none"
    for result in (control, fault):
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
