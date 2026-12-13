"""Exact-version native fixtures for the unanchored all-open peer heuristic."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from tests.native_fixture_support import assert_native_fixture_mounts

RULE_ID = "connector.generic_peer_pin_all_open_unanchored"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_UNANCHORED_CONNECTOR_FIXTURES") != "1",
    reason="native unanchored connector fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(
    ("version", "image"),
    tuple(
        pytest.param(version, image, id=f"kicad-{version}")
        for version, image in KICAD_10_NATIVE_TOOLCHAINS
    ),
)
def test_unanchored_peer_fault_and_control_repeat(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    from kicad_tooling.ci_hosted import HostedLog, connector_unanchored_all_open_fixture_lane

    log = HostedLog(tmp_path, f"native-unanchored-all-open-peer-{version}")
    connector_unanchored_all_open_fixture_lane(tmp_path, version=version, image=image, log=log)
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("connector-unanchored-all-open-peer-fixture/")
    }
    assert set(results) == {
        "connector-unanchored-all-open-peer-fixture/native-export",
        "connector-unanchored-all-open-peer-fixture/fault",
        "connector-unanchored-all-open-peer-fixture/control",
    }

    native = results["connector-unanchored-all-open-peer-fixture/native-export"]
    assert native["status"] == "PASS"
    assert native["kicad_version"] == version
    assert native["image"] == image
    assert_native_fixture_mounts(tmp_path, native["command_receipt"])

    fault = results["connector-unanchored-all-open-peer-fixture/fault"]
    control = results["connector-unanchored-all-open-peer-fixture/control"]
    assert fault["subjects"] == (
        "Lint:PeerPowerPort pin 2: generic peer contact is open everywhere without a shared anchor"
    )
    assert control["subjects"] == "none"
    assert fault["erc_errors"] == control["erc_errors"] == "none"
    assert fault["source_sha256"] == (
        "c047c29330010964bebfd5a5ad4182971d0fff0314c96467eb7fb4bf9c4c5973"
    )
    assert control["source_sha256"] == (
        "6660f5f747291fcfb0684cf0228b65b5ec39f1c018f0f66ed9b2470383d10b67"
    )
    for result in (fault, control):
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
