"""Digest-pinned native cases for unanchored connector alias all-open review."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from tests.native_fixture_support import assert_native_fixture_mounts

RULE_ID = "connector.footprint_peer_pin_all_open_unanchored"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_FOOTPRINT_UNANCHORED_ALL_OPEN_FIXTURES") != "1",
    reason="native footprint-alias fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(
    ("version", "image"),
    tuple(
        pytest.param(version, image, id=f"kicad-{version}")
        for version, image in KICAD_10_NATIVE_TOOLCHAINS
    ),
)
def test_native_alias_fault_and_anchored_control_repeat(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    from kicad_tooling.ci_hosted import (
        HostedLog,
        connector_footprint_unanchored_all_open_fixture_lane,
    )

    log = HostedLog(tmp_path, f"native-footprint-unanchored-all-open-{version}")
    connector_footprint_unanchored_all_open_fixture_lane(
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
        if item.get("stage", "").startswith("connector-footprint-unanchored-all-open-peer-fixture/")
    }
    assert set(results) == {
        "connector-footprint-unanchored-all-open-peer-fixture/native-export",
        "connector-footprint-unanchored-all-open-peer-fixture/fault",
        "connector-footprint-unanchored-all-open-peer-fixture/control",
    }

    native = results["connector-footprint-unanchored-all-open-peer-fixture/native-export"]
    assert native["status"] == "PASS"
    assert native["kicad_version"] == version
    assert native["image"] == image
    assert_native_fixture_mounts(tmp_path, native["command_receipt"])

    fault = results["connector-footprint-unanchored-all-open-peer-fixture/fault"]
    control = results["connector-footprint-unanchored-all-open-peer-fixture/control"]
    assert fault["subjects"] == ("Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2")
    assert control["subjects"] == "none"
    assert fault["erc_errors"] == control["erc_errors"] == "none"
    assert fault["source_sha256"] == (
        "fe07ab1c374d2b388b4e848c149f0d577011e3f060d9e56685ab3086b372c7f5"
    )
    assert control["source_sha256"] == (
        "03b03a2e6af62741df3fc5fcba10a2440bbc2652a67606390a4f53e1b630d366"
    )
    for result in (fault, control):
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
