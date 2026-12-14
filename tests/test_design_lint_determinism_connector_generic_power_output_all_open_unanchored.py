"""Cross-process determinism for unanchored generic power-output peer review."""

from __future__ import annotations

import pytest

from tests.design_lint_fixtures.hashseed_reports import hashseed_probe_reports

RULE_ID = "connector.generic_peer_power_output_all_open_unanchored"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_unanchored_peer_fault_and_control_are_hashseed_stable() -> None:
    reports = hashseed_probe_reports(families=("connector_peer_pins",))
    fault = reports["connector_generic_power_output_all_open_unanchored_fault"]
    control = reports["connector_generic_power_output_all_open_unanchored_control"]
    fault_rules = {item["rule_id"] for item in fault["findings"]}
    control_rules = {item["rule_id"] for item in control["findings"]}

    assert fault["netlist_sha256"] != control["netlist_sha256"]
    assert RULE_ID in fault_rules
    assert RULE_ID not in control_rules

    finding = next(item for item in fault["findings"] if item["rule_id"] == RULE_ID)
    assert finding["mode"] == "review"
    assert finding["evidence"]["peer_identity_basis"] == ["part_id"]
    assert finding["evidence"]["comparison_anchor"] == ["none"]
