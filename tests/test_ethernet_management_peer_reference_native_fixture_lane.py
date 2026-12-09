"""Exact-version native export regression for Ethernet peer references."""

from __future__ import annotations

import json
import os

import pytest

from kicad_tooling.ci_hosted_ethernet_management_peer_reference import (
    ETHERNET_MANAGEMENT_PEER_REFERENCE_TOOLCHAINS,
    ethernet_management_peer_reference_fixture_lane,
)
from kicad_tooling.ci_hosted_support import HostedLog, tooling_checkout_root
from tests.native_fixture_support import assert_native_fixture_mounts

RULE_ID = "bus.ethernet_management_peer_reference_review"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.return_path_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_ETHERNET_MANAGEMENT_PEER_REFERENCE_FIXTURES") != "1",
    reason="Ethernet peer-reference fixtures run in the digest-pinned acceptance lane",
)
def test_native_ethernet_management_peer_reference_fault_and_control_repeat() -> None:
    normalized_by_version: dict[str, dict[str, str]] = {}
    root = tooling_checkout_root()
    for version, image in ETHERNET_MANAGEMENT_PEER_REFERENCE_TOOLCHAINS:
        log = HostedLog(root, f"native-ethernet-management-peer-reference-{version}")
        ethernet_management_peer_reference_fixture_lane(
            root,
            version=version,
            image=image,
            log=log,
        )
        events = tuple(
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        results = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("ethernet-management-peer-reference-fixture/")
        }
        assert set(results) == {
            "ethernet-management-peer-reference-fixture/native-export",
            "ethernet-management-peer-reference-fixture/control",
            "ethernet-management-peer-reference-fixture/fault",
        }
        assert results["ethernet-management-peer-reference-fixture/native-export"]["status"] == (
            "PASS"
        )
        normalized_by_version[version] = {}
        for case, expected_count in (("control", "0"), ("fault", "1")):
            result = results[f"ethernet-management-peer-reference-fixture/{case}"]
            assert result["status"] == "PASS"
            assert result["kicad_version"] == version
            assert result["candidate_count"] == expected_count
            assert result["repeatable"] == "true"
            assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
            for field in ("source_sha256", "normalized_netlist_sha256"):
                digest = result[field]
                assert len(digest) == 64
                assert all(character in "0123456789abcdef" for character in digest)
            normalized_by_version[version][case] = result["normalized_netlist_sha256"]
            assert_native_fixture_mounts(root, result["command_receipt"])
    assert normalized_by_version["10.0.0"] == normalized_by_version["10.0.5"]
