"""Three-process determinism for the opt-in unanchored connector prompt."""

from __future__ import annotations

import pytest

from tests.design_lint_fixtures.hashseed_reports import hashseed_probe_reports

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(
        rule_id="connector.footprint_peer_pin_metadata_open_part_id_without_anchor"
    ),
]


def test_unanchored_open_metadata_reports_are_hashseed_stable() -> None:
    reports = hashseed_probe_reports(families=("connector_peer_metadata_open_without_anchor",))

    fault = reports["connector_peer_metadata_open_without_anchor_fault"]
    control = reports["connector_peer_metadata_open_without_anchor_control"]
    rule_id = "connector.footprint_peer_pin_metadata_open_part_id_without_anchor"
    assert fault["netlist_sha256"] != control["netlist_sha256"]
    assert rule_id in {item["rule_id"] for item in fault["findings"]}
    assert rule_id not in {item["rule_id"] for item in control["findings"]}
