"""Cross-process determinism for generic power-input peer open-outlier review."""

from __future__ import annotations

import pytest

from tests.design_lint_fixtures.hashseed_reports import hashseed_probe_reports

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="connector.generic_peer_power_input_open_outlier"),
]


def test_generic_power_input_open_outlier_fault_and_control_are_hashseed_stable() -> None:
    reports = hashseed_probe_reports(families=("connector_peer_pins",))
    fault = reports["connector_generic_power_input_open_outlier_fault"]
    control = reports["connector_generic_power_input_open_outlier_control"]
    fault_rules = {item["rule_id"] for item in fault["findings"]}
    control_rules = {item["rule_id"] for item in control["findings"]}

    assert fault["netlist_sha256"] != control["netlist_sha256"]
    assert "connector.generic_peer_power_input_open_outlier" in fault_rules
    assert "connector.generic_peer_power_input_open_outlier" not in control_rules
    finding = next(
        item
        for item in fault["findings"]
        if item["rule_id"] == "connector.generic_peer_power_input_open_outlier"
    )
    assert finding["mode"] == "review"
    assert finding["evidence"]["open_peer_pins"] == ["J4.2"]
