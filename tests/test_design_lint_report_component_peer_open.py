"""Saved generic component-peer open findings replay exact native source rows."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.component_peer_pin_support import lint_report
from tests.design_lint_fixtures.component_peer_pin_all_open import (
    generic_component_peer_mixed_netlist,
    generic_component_peer_netlist,
)

ALL_OPEN_RULE_ID = "component.generic_peer_pin_all_open"
MIXED_OPEN_RULE_ID = "component.generic_peer_pin_mixed_open"
pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]


def _report(rule_id: str, observed: NetlistContract) -> DesignLintReport:
    return lint_report(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=rule_id,
                    mode="review",
                    reason="Synthetic report replay review",
                ),
            )
        ),
    )


@pytest.mark.design_lint_rule(rule_id=ALL_OPEN_RULE_ID)
def test_schema_51_retains_and_replays_exact_all_open_peer_facts() -> None:
    report = _report(
        ALL_OPEN_RULE_ID,
        generic_component_peer_netlist(
            symbols={"U1": "Synthetic:PeerA", "U2": "Synthetic:PeerB"},
            part_ids={"U1": "PART-PEER", "U2": "PART-PEER"},
            values={"U1": "module", "U2": "module"},
            footprints={"U1": "Package:Peer", "U2": "Package:Peer"},
        ),
    )
    coverage = next(
        item for item in report.component_peer_pin_coverage if item.rule_id == ALL_OPEN_RULE_ID
    )

    assert report.schema_version == "60"
    assert coverage.generic_peer_pin_open_sources is not None
    assert len(coverage.generic_peer_pin_open_sources) == 1
    source = coverage.generic_peer_pin_open_sources[0]
    assert source.peer_identity_basis == "part_id"
    assert source.peer_identity == "PART-PEER"
    assert source.peer_symbols == ("Synthetic:PeerA", "Synthetic:PeerB")
    assert tuple(item.reference for item in source.components) == ("U1", "U2")
    assert tuple((item.pin, item.nets, item.function) for item in source.assignments) == (
        ("U1.2", (), "Pin_2"),
        ("U2.2", (), "Pin_2"),
    )
    assert source.shared_anchor_contacts == ("U1.1 / U2.1 -> SHARED",)
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


@pytest.mark.design_lint_rule(rule_id=MIXED_OPEN_RULE_ID)
def test_schema_51_retains_and_replays_mixed_open_peer_facts() -> None:
    report = _report(MIXED_OPEN_RULE_ID, generic_component_peer_mixed_netlist())
    coverage = next(
        item for item in report.component_peer_pin_coverage if item.rule_id == MIXED_OPEN_RULE_ID
    )

    assert report.schema_version == "60"
    assert coverage.generic_peer_pin_open_sources is not None
    assert len(coverage.generic_peer_pin_open_sources) == 1
    source = coverage.generic_peer_pin_open_sources[0]
    assert source.peer_identity_basis == "exact_symbol"
    assert tuple((item.pin, item.nets, item.function) for item in source.assignments) == (
        ("U1.2", ("LOAD",), "Pin_2"),
        ("U2.2", ("LOAD",), "Pin_2"),
        ("U3.2", (), "Pin_2"),
    )
    assert source.shared_anchor_contacts == ("U1.1 / U2.1 / U3.1 -> SHARED",)
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


@pytest.mark.parametrize(
    "rule_id",
    (
        pytest.param(
            ALL_OPEN_RULE_ID, marks=pytest.mark.design_lint_rule(rule_id=ALL_OPEN_RULE_ID)
        ),
        pytest.param(
            MIXED_OPEN_RULE_ID, marks=pytest.mark.design_lint_rule(rule_id=MIXED_OPEN_RULE_ID)
        ),
    ),
)
def test_changed_anchor_source_cannot_hide_behind_the_same_finding_count(rule_id: str) -> None:
    observed = (
        generic_component_peer_netlist()
        if rule_id == ALL_OPEN_RULE_ID
        else generic_component_peer_mixed_netlist()
    )
    payload = json.loads(_report(rule_id, observed).model_dump_json())
    coverage = next(
        item for item in payload["component_peer_pin_coverage"] if item["rule_id"] == rule_id
    )
    coverage["generic_peer_pin_open_sources"][0]["shared_anchors"][0]["net"] = "ALTERED"

    with pytest.raises(
        ValueError,
        match="Generic component-peer open findings must match retained source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


@pytest.mark.design_lint_rule(rule_id=ALL_OPEN_RULE_ID)
def test_all_open_source_rejects_an_assigned_peer() -> None:
    payload = json.loads(
        _report(ALL_OPEN_RULE_ID, generic_component_peer_netlist()).model_dump_json()
    )
    coverage = next(
        item
        for item in payload["component_peer_pin_coverage"]
        if item["rule_id"] == ALL_OPEN_RULE_ID
    )
    coverage["generic_peer_pin_open_sources"][0]["assignments"][0]["nets"] = ["LOAD"]

    with pytest.raises(ValueError, match="All-open component peers require every target pin open"):
        DesignLintReport.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize(
    "rule_id",
    (
        pytest.param(
            ALL_OPEN_RULE_ID, marks=pytest.mark.design_lint_rule(rule_id=ALL_OPEN_RULE_ID)
        ),
        pytest.param(
            MIXED_OPEN_RULE_ID, marks=pytest.mark.design_lint_rule(rule_id=MIXED_OPEN_RULE_ID)
        ),
    ),
)
def test_current_schema_requires_empty_source_rows_and_schema_50_remains_readable(
    rule_id: str,
) -> None:
    report = _report(
        rule_id,
        generic_component_peer_netlist(
            references=("U1", "U2", "U3"),
            anchor_nets=("SHARED", "SHARED", "SHARED"),
            target_nets=("LOAD", "LOAD", "LOAD"),
            target_types=("passive", "passive", "passive"),
        ),
    )
    payload = json.loads(report.model_dump_json())
    open_coverage = tuple(
        item
        for item in payload["component_peer_pin_coverage"]
        if item["rule_id"] in {ALL_OPEN_RULE_ID, MIXED_OPEN_RULE_ID}
    )
    assert all(item["finding_count"] == 0 for item in open_coverage)
    assert all(item["generic_peer_pin_open_sources"] == [] for item in open_coverage)
    for item in open_coverage:
        item["generic_peer_pin_open_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v51 requires component peer open source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    payload["schema_version"] = "50"
    payload.pop("protocol_candidate_source_scan", None)
    legacy = DesignLintReport.model_validate_json(json.dumps(payload))
    assert legacy.schema_version == "50"
