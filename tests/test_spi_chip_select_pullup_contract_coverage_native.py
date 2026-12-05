"""Exact-version KiCad exports for SPI pull-up path coverage."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_spi_chip_select_pullup_contract import (
    SPI_PULLUP_CONTRACT_TOOLCHAINS,
    spi_chip_select_pullup_contract_fixture_lane,
)
from kicad_tooling.ci_hosted_support import HostedLog
from tests.electrical_spi_support import spi_chip_select_pullup_analysis
from tests.native_fixture_support import assert_native_fixture_mounts

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

RULE_ID = "bus.spi_chip_select_pullup_contract_coverage"
PROJECT_TOOLCHAINS = tuple(
    pytest.param(version, image, id=f"kicad-{version}")
    for version, image in SPI_PULLUP_CONTRACT_TOOLCHAINS
)


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_SPI_CHIP_SELECT_PULLUP_CONTRACT_FIXTURES") != "1",
    reason="SPI chip-select pull-up fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(("version", "image"), PROJECT_TOOLCHAINS)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_spi_chip_select_pullup_contract_fault_and_control_repeat(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    log = HostedLog(tmp_path, f"native-spi-chip-select-pullup-{version}")
    control = spi_chip_select_pullup_analysis(
        endpoint_pin="U1.1",
        controller_reference="U0",
    )
    fault = spi_chip_select_pullup_analysis(
        endpoint_pin="U1.1",
        controller_reference="U0",
        minimum_resistance_ohms=20_000,
        maximum_resistance_ohms=30_000,
    )
    repository = Path(__file__).resolve().parents[1]
    spi_chip_select_pullup_contract_fixture_lane(
        repository,
        version=version,
        image=image,
        log=log,
        control_analysis=control,
        fault_analysis=fault,
    )
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("spi-chip-select-pullup-fixture/")
    }

    assert set(results) == {
        "spi-chip-select-pullup-fixture/native-export",
        "spi-chip-select-pullup-fixture/control",
        "spi-chip-select-pullup-fixture/fault",
    }
    native_export = results["spi-chip-select-pullup-fixture/native-export"]
    assert_native_fixture_mounts(repository, native_export["command_receipt"])
    control_result = results["spi-chip-select-pullup-fixture/control"]
    fault_result = results["spi-chip-select-pullup-fixture/fault"]
    assert control_result["finding_subject"] == "none"
    assert fault_result["finding_subject"] == (
        "SPI_CS_N: SPI chip-select pull-up requirement coverage"
    )
    for result in (control_result, fault_result):
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert re.fullmatch(r"[0-9a-f]{64}", result["source_sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", result["contract_sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", result["netlist_sha256"])
    assert control_result["contract_sha256"] != fault_result["contract_sha256"]
