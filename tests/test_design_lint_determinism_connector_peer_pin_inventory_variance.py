"""Cross-process determinism for exact-part peer inventory review."""

from __future__ import annotations

import pytest

from tests.design_lint_fixtures.hashseed_reports import hashseed_probe_reports

RULE_ID = "connector.footprint_peer_pin_inventory_variance_part_id"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_peer_inventory_fault_and_control_reports_are_hashseed_stable() -> None:
    reports = hashseed_probe_reports(families=("connector_peer_pin_inventory_variance",))
    fault = reports["connector_peer_pin_inventory_variance_fault"]
    control = reports["connector_peer_pin_inventory_variance_control"]

    assert fault["netlist_sha256"] != control["netlist_sha256"]
    assert RULE_ID in {item["rule_id"] for item in fault["findings"]}
    assert RULE_ID not in {item["rule_id"] for item in control["findings"]}
