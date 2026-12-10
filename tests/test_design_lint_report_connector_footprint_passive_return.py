"""Bind footprint-alias return findings to retained typed peer assignments."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.models import DesignLintReport
from tests.connector_footprint_peer_support import (
    lint_report,
    named_passive_contact_divergence_netlist,
)
from tests.design_lint_fixtures.connector_passive_return_divergence import (
    RULE_ID,
    passive_return_divergence_policy,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]


def _report() -> DesignLintReport:
    return lint_report(
        named_passive_contact_divergence_netlist(function="GND"),
        passive_return_divergence_policy(),
    )


def test_schema_28_retains_and_roundtrips_passive_return_peer_sources() -> None:
    report = _report()

    assert report.schema_version == "60"
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    sources = coverage.footprint_passive_return_candidate_sources
    assert sources is not None
    assert (
        len(sources)
        == coverage.footprint_alias_coverage.passive_return_divergence_finding_count
        == 1
    )
    source = sources[0]
    assert source.pin_function == "GND"
    assert source.pin_electrical_type.casefold() == "passive"
    assert source.common_anchor_pin_numbers == ("1",)
    assert tuple((peer.pin, peer.assigned_net) for peer in source.peer_assignments) == (
        ("J1.2", "AUX_A"),
        ("J2.2", "AUX_B"),
    )
    assert {peer.symbol for peer in source.peer_assignments} == {
        "Synthetic:GenericPort",
        "Synthetic:GenericPortAlias",
    }
    assert all(peer.part_id is None and not peer.is_dnp for peer in source.peer_assignments)
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_same_count_cannot_hide_changed_return_assignment_source() -> None:
    payload = _report().model_dump(mode="json")
    sources = payload["connector_peer_pin_coverage"]["footprint_passive_return_candidate_sources"]
    sources[0]["peer_assignments"][1]["assigned_net"] = "RETURN_C"

    with pytest.raises(
        ValueError,
        match="Passive-return connector findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_changed_finding_text_cannot_outlive_its_return_source_projection() -> None:
    payload = _report().model_dump(mode="json")
    finding = next(item for item in payload["findings"] if item["rule_id"] == RULE_ID)
    finding["message"] += " altered"

    with pytest.raises(
        ValueError,
        match="Passive-return connector findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_28_requires_source_rows_and_schema_27_keeps_count_compatibility() -> None:
    payload = _report().model_dump(mode="json")
    payload["connector_peer_pin_coverage"]["footprint_passive_return_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v28 requires passive-return connector source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    legacy = _report().model_dump(mode="json")
    legacy["schema_version"] = "27"
    legacy.pop("protocol_candidate_source_scan", None)
    legacy["connector_peer_pin_coverage"].pop("footprint_passive_return_candidate_sources")
    restored = DesignLintReport.model_validate_json(json.dumps(legacy))

    assert restored.schema_version == "27"
    assert restored.connector_peer_pin_coverage is not None
    assert restored.connector_peer_pin_coverage.footprint_passive_return_candidate_sources is None
