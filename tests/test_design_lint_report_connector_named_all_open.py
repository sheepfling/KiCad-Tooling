"""Bind named footprint all-open findings to exact native peer source rows."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.models import DesignLintReport
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import (
    lint_report,
    named_power_input_all_open_netlist,
    named_power_output_all_open_netlist,
    named_signal_all_open_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]

_RULE_CASES = (
    pytest.param(
        named_power_input_all_open_netlist(),
        "connector.footprint_named_power_input_all_open",
        marks=(
            pytest.mark.power_lint,
            pytest.mark.design_lint_rule(rule_id="connector.footprint_named_power_input_all_open"),
        ),
        id="power-input",
    ),
    pytest.param(
        named_power_output_all_open_netlist(),
        "connector.footprint_named_power_output_all_open",
        marks=(
            pytest.mark.power_lint,
            pytest.mark.design_lint_rule(rule_id="connector.footprint_named_power_output_all_open"),
        ),
        id="power-output",
    ),
    pytest.param(
        named_signal_all_open_netlist(),
        "connector.footprint_named_signal_all_open",
        marks=(
            pytest.mark.interface_lint,
            pytest.mark.design_lint_rule(rule_id="connector.footprint_named_signal_all_open"),
        ),
        id="signal",
    ),
    pytest.param(
        named_power_input_all_open_netlist(function="VCC", electrical_type="passive"),
        "connector.footprint_passive_supply_all_open",
        marks=(
            pytest.mark.power_lint,
            pytest.mark.design_lint_rule(rule_id="connector.footprint_passive_supply_all_open"),
        ),
        id="passive-supply",
    ),
)


@pytest.mark.parametrize(("source", "rule_id"), _RULE_CASES)
def test_named_all_open_rows_roundtrip_for_each_rule(
    source: NetlistContract,
    rule_id: str,
) -> None:
    report = lint_report(source)

    assert report.schema_version == "60"
    assert any(finding.rule_id == rule_id for finding in report.findings)
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    rows = coverage.footprint_named_all_open_candidate_sources
    assert rows is not None
    assert len(rows) == 1
    candidate = rows[0]
    assert candidate.rule_id == rule_id
    assert tuple(peer.pin for peer in candidate.peer_assignments) == ("J1.2", "J2.2")
    assert all(peer.assignments == () for peer in candidate.peer_assignments)
    assert tuple(anchor.pin_number for anchor in candidate.shared_anchors) == ("1",)
    assert tuple(item.net for item in candidate.shared_anchors[0].assignments) == ("GND", "GND")
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_same_count_cannot_hide_changed_named_all_open_anchor_source() -> None:
    payload = lint_report(named_power_input_all_open_netlist()).model_dump(mode="json")
    sources = payload["connector_peer_pin_coverage"]["footprint_named_all_open_candidate_sources"]
    sources[0]["shared_anchors"][0]["assignments"][1]["net"] = "OTHER_NET"

    with pytest.raises(ValueError, match="Named all-open anchors must retain one exact shared"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_changed_named_all_open_finding_message_cannot_outlive_source_projection() -> None:
    payload = lint_report(named_power_output_all_open_netlist()).model_dump(mode="json")
    finding = next(
        item
        for item in payload["findings"]
        if item["rule_id"] == "connector.footprint_named_power_output_all_open"
    )
    finding["message"] += " altered"

    with pytest.raises(
        ValueError,
        match="Named connector all-open findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_30_requires_rows_and_schema_29_keeps_count_compatibility() -> None:
    current = lint_report(named_signal_all_open_netlist()).model_dump(mode="json")
    current["connector_peer_pin_coverage"]["footprint_named_all_open_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v30 requires named connector all-open source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(current))

    legacy = lint_report(named_signal_all_open_netlist()).model_dump(mode="json")
    legacy["schema_version"] = "29"
    legacy.pop("protocol_candidate_source_scan", None)
    legacy["connector_peer_pin_coverage"]["footprint_named_all_open_candidate_sources"] = None
    restored = DesignLintReport.model_validate_json(json.dumps(legacy))

    assert restored.schema_version == "29"
    assert restored.connector_peer_pin_coverage is not None
    assert restored.connector_peer_pin_coverage.footprint_named_all_open_candidate_sources is None
