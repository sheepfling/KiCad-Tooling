"""Report rows retain source facts for generic peer power-input review."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.component_peer_pin_support import lint_report
from tests.component_peer_power_input_support import (
    GENERIC_PEER_POWER_INPUT_RULE_ID,
    generic_peer_power_input_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]
RULE_ID = GENERIC_PEER_POWER_INPUT_RULE_ID


def _divergence_report() -> DesignLintReport:
    return lint_report(generic_peer_power_input_netlist(), DesignLintPolicy())


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_current_schema_retains_and_round_trips_power_input_source_rows() -> None:
    report = _divergence_report()
    coverage = next(item for item in report.component_peer_pin_coverage if item.rule_id == RULE_ID)

    assert report.schema_version == "60"
    assert coverage.power_input_assignment_divergence_sources is not None
    assert len(coverage.power_input_assignment_divergence_sources) == 1
    source = coverage.power_input_assignment_divergence_sources[0]
    assert source.peer_identity_basis == "exact_symbol"
    assert source.peer_identity == "Lint:GenericPowerInputPeer"
    assert tuple(item.reference for item in source.components) == ("U1", "U2")
    assert tuple((item.pin, item.net, item.function) for item in source.assignments) == (
        ("U1.1", "SYNTHETIC_RAIL_A", "1"),
        ("U2.1", "SYNTHETIC_RAIL_B", "1"),
    )
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.evidence["pin_functions"] == ("U1.1=1", "U2.1=1")
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_same_finding_count_cannot_hide_changed_power_input_source() -> None:
    payload = json.loads(_divergence_report().model_dump_json())
    coverage = next(
        item for item in payload["component_peer_pin_coverage"] if item["rule_id"] == RULE_ID
    )
    coverage["power_input_assignment_divergence_sources"][0]["assignments"][0]["net"] = (
        "SYNTHETIC_RAIL_C"
    )

    with pytest.raises(
        ValueError,
        match="Generic power-input divergence findings must match retained source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_current_schema_requires_sources_while_schema_31_keeps_count_compatibility() -> None:
    payload = json.loads(_divergence_report().model_dump_json())
    coverage = next(
        item for item in payload["component_peer_pin_coverage"] if item["rule_id"] == RULE_ID
    )
    coverage["power_input_assignment_divergence_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v32 requires generic power-input divergence sources",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    payload["schema_version"] = "31"
    payload.pop("protocol_candidate_source_scan", None)
    legacy = DesignLintReport.model_validate_json(json.dumps(payload))
    assert legacy.schema_version == "31"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_row_count_must_match_power_input_findings() -> None:
    payload = json.loads(_divergence_report().model_dump_json())
    coverage = next(
        item for item in payload["component_peer_pin_coverage"] if item["rule_id"] == RULE_ID
    )
    coverage["power_input_assignment_divergence_sources"] = []

    with pytest.raises(
        ValueError, match="Generic power-input source rows must match finding counts"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))
