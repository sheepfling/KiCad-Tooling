"""Cross-process determinism for connector function-metadata review reports."""

from __future__ import annotations

import pytest
from pydantic import JsonValue

from tests.design_lint_fixtures.hashseed_reports import hashseed_probe_reports

RULE_ID = "connector.footprint_peer_pin_function_metadata_incomplete"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.slow,
]


def _rule_findings(report: dict[str, JsonValue]) -> list[dict[str, JsonValue]]:
    findings_value = report.get("findings")
    assert isinstance(findings_value, list)
    return [
        item for item in findings_value if isinstance(item, dict) and item.get("rule_id") == RULE_ID
    ]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_peer_function_metadata_fault_and_control_reports_are_hashseed_stable() -> None:
    reports = hashseed_probe_reports(families=("connector_peer_function_metadata",))
    fault_value = reports["connector_peer_function_metadata_fault"]
    control_value = reports["connector_peer_function_metadata_control"]
    assert isinstance(fault_value, dict)
    assert isinstance(control_value, dict)
    fault: dict[str, JsonValue] = fault_value
    control: dict[str, JsonValue] = control_value

    fault_findings = _rule_findings(fault)
    assert len(fault_findings) == 1
    assert fault.get("status") == "REVIEW"
    assert not _rule_findings(control)
    assert control.get("status") == "PASS"
    assert fault.get("netlist_sha256") != control.get("netlist_sha256")
    evidence_value = fault_findings[0].get("evidence")
    assert isinstance(evidence_value, dict)
    evidence: dict[str, JsonValue] = evidence_value
    assert evidence.get("generic_function_peers") == ["J1"]
    assert evidence.get("peer_pin_functions") == ["J1.2=Pin_2", "J2.2=UART_TX"]
