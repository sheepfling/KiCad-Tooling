"""Reconcile named footprint open-outliers with retained native source rows."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
)
from tests.connector_footprint_peer_support import lint_report, peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]

_RULE_CASES = (
    (
        "connector.footprint_named_power_input_open_outlier",
        ("GND", "BIAS_IN"),
        ("passive", "power_in"),
    ),
    (
        "connector.footprint_named_power_output_open_outlier",
        ("GND", "VOUT"),
        ("passive", "power_out"),
    ),
    (
        "connector.footprint_named_signal_input_open_outlier",
        ("GND", "UART_RX"),
        ("passive", "input"),
    ),
    (
        "connector.footprint_named_signal_output_open_outlier",
        ("GND", "UART_TX"),
        ("passive", "output"),
    ),
    (
        "connector.footprint_named_passive_open_outlier",
        ("GND", "FILTER"),
        ("passive", "passive"),
    ),
    (
        "connector.footprint_named_signal_mode_dependent_open_outlier",
        ("GND", "DATA_IO"),
        ("passive", "bidirectional"),
    ),
    (
        "connector.footprint_passive_supply_open_outlier",
        ("GND", "VCC"),
        ("passive", "passive"),
    ),
)


def _report(rule_id: str, functions: tuple[str, str], types: tuple[str, str]) -> DesignLintReport:
    source = peer_netlist(
        assignments=(("GND", "GND"), ("SIGNAL_NET", None)),
        functions=functions,
        electrical_types=types,
    )
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=rule_id,
                mode="review",
                reason="Synthetic report replay requires this named peer rule.",
            ),
        )
    )
    return lint_report(source, policy)


@pytest.mark.parametrize(("rule_id", "functions", "types"), _RULE_CASES)
def test_schema_48_retains_and_replays_each_named_open_outlier(
    rule_id: str,
    functions: tuple[str, str],
    types: tuple[str, str],
) -> None:
    report = _report(rule_id, functions, types)

    assert report.schema_version == "60"
    assert sum(finding.rule_id == rule_id for finding in report.findings) == 1
    assert report.connector_peer_pin_coverage is not None
    alias = report.connector_peer_pin_coverage.footprint_alias_coverage
    sources = alias.footprint_named_open_outlier_candidate_sources
    assert sources is not None
    assert tuple(source.rule_id for source in sources) == (rule_id,)
    assert tuple(peer.reference for peer in sources[0].peers) == ("J1", "J2")
    assert tuple(peer.assignments for peer in sources[0].peers) == (("SIGNAL_NET",), ())
    assert sources[0].common_anchors[0].assignments[0].net == "GND"
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_same_count_cannot_hide_a_changed_named_open_source_assignment() -> None:
    report = _report(*_RULE_CASES[0])
    payload = report.model_dump(mode="json")
    alias = payload["connector_peer_pin_coverage"]["footprint_alias_coverage"]
    source = alias["footprint_named_open_outlier_candidate_sources"][0]
    source["peers"][0]["assignments"] = ["ALTERED_NET"]

    with pytest.raises(
        ValueError,
        match="Named footprint open-outlier findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_48_requires_named_open_source_rows_and_schema_47_remains_compatible() -> None:
    current = _report(*_RULE_CASES[0]).model_dump(mode="json")
    alias = current["connector_peer_pin_coverage"]["footprint_alias_coverage"]
    alias["footprint_named_open_outlier_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v48 requires named footprint open-outlier source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(current))

    legacy = _report(*_RULE_CASES[0]).model_dump(mode="json")
    legacy["schema_version"] = "47"
    legacy.pop("protocol_candidate_source_scan", None)
    legacy_alias = legacy["connector_peer_pin_coverage"]["footprint_alias_coverage"]
    legacy_alias["footprint_named_open_outlier_candidate_sources"] = None
    restored = DesignLintReport.model_validate_json(json.dumps(legacy))

    assert restored.schema_version == "47"
    assert restored.connector_peer_pin_coverage is not None
    assert (
        restored.connector_peer_pin_coverage.footprint_alias_coverage.footprint_named_open_outlier_candidate_sources
        is None
    )
