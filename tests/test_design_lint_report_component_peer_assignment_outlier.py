"""Report source rows bind generic component-peer assignment findings."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.component_peer_pin_support import lint_report, peer_component_pin_netlist

RULE_ID = "component.generic_peer_pin_assignment_outlier"
pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]


def _part_id_report() -> DesignLintReport:
    observed = peer_component_pin_netlist(
        references=("U1", "U2", "U3"),
        pin_nets=("PEER_DATA", "PEER_DATA", "OTHER_DATA"),
        symbols={"U1": "Synthetic:PeerA", "U2": "Synthetic:PeerB", "U3": "Synthetic:PeerB"},
        pin_electrical_types=("passive", "passive", "passive"),
        pin_function="Pin_2",
        part_ids={"U1": "PART-PEER-1", "U2": "PART-PEER-1", "U3": "PART-PEER-1"},
        values={"U1": "module", "U2": "module", "U3": "module"},
        footprints={"U1": "Package:Peer", "U2": "Package:Peer", "U3": "Package:Peer"},
    )
    return lint_report(observed, DesignLintPolicy())


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_schema_26_retains_peer_identity_assignment_and_anchor_sources() -> None:
    report = _part_id_report()
    coverage = next(item for item in report.component_peer_pin_coverage if item.rule_id == RULE_ID)

    assert report.schema_version == "60"
    assert coverage.generic_peer_pin_assignment_outlier_sources is not None
    assert len(coverage.generic_peer_pin_assignment_outlier_sources) == 1
    source = coverage.generic_peer_pin_assignment_outlier_sources[0]
    assert source.peer_identity_basis == "part_id"
    assert source.peer_identity == "PART-PEER-1"
    assert source.peer_symbols == ("Synthetic:PeerA", "Synthetic:PeerB")
    assert tuple(item.reference for item in source.components) == ("U1", "U2", "U3")
    assert tuple(item.pin for item in source.assignments) == ("U1.2", "U2.2", "U3.2")
    assert source.majority_net == "PEER_DATA"
    assert source.outlier_pins == ("U3.2",)
    assert source.shared_anchor_contacts == ("U1.1 / U2.1 / U3.1 -> DATA",)
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.evidence["peer_component_references"] == ("U1", "U2", "U3")
    assert finding.evidence["peer_component_values"] == ("module", "module", "module")
    assert finding.evidence["peer_component_footprints"] == (
        "Package:Peer",
        "Package:Peer",
        "Package:Peer",
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_same_candidate_count_cannot_hide_changed_assignment_source() -> None:
    payload = json.loads(_part_id_report().model_dump_json())
    coverage = next(
        item for item in payload["component_peer_pin_coverage"] if item["rule_id"] == RULE_ID
    )
    coverage["generic_peer_pin_assignment_outlier_sources"][0]["assignments"][2]["net"] = (
        "ALTERNATE_OUTLIER"
    )

    with pytest.raises(
        ValueError,
        match="Generic component-peer assignment findings must match retained source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_current_schema_requires_sources_and_schema_25_keeps_count_compatibility() -> None:
    payload = json.loads(_part_id_report().model_dump_json())
    coverage = next(
        item for item in payload["component_peer_pin_coverage"] if item["rule_id"] == RULE_ID
    )
    coverage["generic_peer_pin_assignment_outlier_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v26 requires generic component-peer assignment sources",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    payload["schema_version"] = "25"
    payload.pop("protocol_candidate_source_scan", None)
    legacy = DesignLintReport.model_validate_json(json.dumps(payload))
    assert legacy.schema_version == "25"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_row_count_must_match_peer_candidate_count() -> None:
    payload = json.loads(_part_id_report().model_dump_json())
    coverage = next(
        item for item in payload["component_peer_pin_coverage"] if item["rule_id"] == RULE_ID
    )
    coverage["generic_peer_pin_assignment_outlier_sources"] = []

    with pytest.raises(
        ValueError, match="Generic peer source rows must match candidate group counts"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))
