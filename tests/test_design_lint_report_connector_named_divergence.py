"""Bind named footprint-divergence findings to typed native peer rows."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.models import DesignLintReport
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import (
    lint_report,
    named_passive_contact_divergence_netlist,
    named_power_input_divergence_netlist,
    named_power_output_divergence_netlist,
    peer_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]

_RULE_CASES = (
    pytest.param(
        peer_netlist(
            assignments=(("GND", "GND"), ("TX_A", "TX_B")),
            functions=("Pin_1", "UART_TX"),
            electrical_types=("passive", "output"),
        ),
        "connector.footprint_named_signal_assignment_divergence",
        marks=pytest.mark.interface_lint,
        id="named-signal",
    ),
    pytest.param(
        named_power_input_divergence_netlist(),
        "connector.footprint_named_power_input_assignment_divergence",
        marks=pytest.mark.power_lint,
        id="power-input",
    ),
    pytest.param(
        named_power_output_divergence_netlist(),
        "connector.footprint_named_power_output_assignment_divergence",
        marks=pytest.mark.power_lint,
        id="power-output",
    ),
    pytest.param(
        named_passive_contact_divergence_netlist(function="AUX_DETECT"),
        "connector.footprint_named_passive_assignment_divergence",
        id="named-passive",
    ),
    pytest.param(
        named_passive_contact_divergence_netlist(function="VCC"),
        "connector.footprint_passive_supply_assignment_divergence",
        marks=pytest.mark.power_lint,
        id="passive-supply",
    ),
)


@pytest.mark.parametrize(("source", "rule_id"), _RULE_CASES)
def test_named_divergence_rows_roundtrip_for_each_rule(
    source: NetlistContract,
    rule_id: str,
) -> None:
    report = lint_report(source)

    assert report.schema_version == "60"
    assert any(finding.rule_id == rule_id for finding in report.findings)
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    rows = coverage.footprint_named_divergence_candidate_sources
    assert rows is not None
    assert len(rows) == 1
    assert rows[0].rule_id == rule_id
    assert tuple(peer.pin for peer in rows[0].peer_assignments) == ("J1.2", "J2.2")
    assert len({peer.assigned_net for peer in rows[0].peer_assignments}) == 2
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_same_count_cannot_hide_changed_named_divergence_assignment() -> None:
    payload = lint_report(named_power_input_divergence_netlist()).model_dump(mode="json")
    sources = payload["connector_peer_pin_coverage"]["footprint_named_divergence_candidate_sources"]
    sources[0]["peer_assignments"][1]["assigned_net"] = "BIAS_C"

    with pytest.raises(
        ValueError,
        match="Named connector-divergence findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_changed_named_divergence_message_cannot_outlive_its_source_projection() -> None:
    payload = lint_report(named_power_output_divergence_netlist()).model_dump(mode="json")
    finding = next(
        item
        for item in payload["findings"]
        if item["rule_id"] == "connector.footprint_named_power_output_assignment_divergence"
    )
    finding["message"] += " altered"

    with pytest.raises(
        ValueError,
        match="Named connector-divergence findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_29_requires_rows_and_schema_28_retains_count_compatibility() -> None:
    current = lint_report(named_power_input_divergence_netlist()).model_dump(mode="json")
    current["connector_peer_pin_coverage"]["footprint_named_divergence_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v29 requires named connector-divergence source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(current))

    legacy = lint_report(named_power_input_divergence_netlist()).model_dump(mode="json")
    legacy["schema_version"] = "28"
    legacy.pop("protocol_candidate_source_scan", None)
    legacy["connector_peer_pin_coverage"]["footprint_named_divergence_candidate_sources"] = None
    restored = DesignLintReport.model_validate_json(json.dumps(legacy))

    assert restored.schema_version == "28"
    assert restored.connector_peer_pin_coverage is not None
    assert restored.connector_peer_pin_coverage.footprint_named_divergence_candidate_sources is None
