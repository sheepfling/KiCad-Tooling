"""Three-process determinism for exact-part open-metadata review reports."""

from __future__ import annotations

import pytest

from tests.design_lint_fixtures.hashseed_reports import hashseed_probe_reports

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="connector.footprint_peer_pin_metadata_open_part_id"),
]


def test_peer_metadata_open_part_id_fault_and_control_reports_are_hashseed_stable() -> None:
    reports = hashseed_probe_reports(families=("connector_peer_metadata_open_part_id",))

    fault = reports["connector_peer_metadata_open_part_id_fault"]
    control = reports["connector_peer_metadata_open_part_id_control"]
    assert fault["netlist_sha256"] != control["netlist_sha256"]
    assert "connector.footprint_peer_pin_metadata_open_part_id" in {
        item["rule_id"] for item in fault["findings"]
    }
    assert "connector.footprint_peer_pin_metadata_open_part_id" not in {
        item["rule_id"] for item in control["findings"]
    }
