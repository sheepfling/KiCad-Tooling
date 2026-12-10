"""Reconcile generic footprint-peer findings with retained typed source rows."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.models import DesignLintReport
from tests.connector_footprint_peer_support import lint_report, peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]

_DIVERGENCE_RULE_ID = "connector.footprint_peer_pin_assignment_divergence"
_OPEN_OUTLIER_RULE_ID = "connector.footprint_peer_pin_open_outlier"
_ALL_OPEN_RULE_ID = "connector.footprint_peer_pin_all_open"


def _divergence_report() -> DesignLintReport:
    return lint_report(peer_netlist())


def _all_open_report() -> DesignLintReport:
    return lint_report(peer_netlist(assignments=(("GND", "GND"), (None, None))))


def _open_outlier_report() -> DesignLintReport:
    return lint_report(peer_netlist(assignments=(("GND", "GND"), (None, "DATA"))))


@pytest.mark.parametrize(
    ("report_factory", "rule_id"),
    (
        (_divergence_report, _DIVERGENCE_RULE_ID),
        (_open_outlier_report, _OPEN_OUTLIER_RULE_ID),
        (_all_open_report, _ALL_OPEN_RULE_ID),
    ),
    ids=("divergence", "open-outlier", "all-open"),
)
def test_schema_48_retains_and_replays_generic_footprint_candidates(
    report_factory,
    rule_id: str,
) -> None:
    report = report_factory()

    assert report.schema_version == "60"
    assert any(finding.rule_id == rule_id for finding in report.findings)
    assert report.connector_peer_pin_coverage is not None
    coverage = report.connector_peer_pin_coverage.footprint_alias_coverage
    sources = coverage.footprint_peer_pin_candidate_sources
    assert sources is not None
    assert tuple(source.rule_id for source in sources) == (rule_id,)
    assert tuple(row.pin for row in sources[0].assignments) == ("J1.2", "J2.2")
    assert sources[0].pin_electrical_type == (
        "passive" if rule_id == _OPEN_OUTLIER_RULE_ID else None
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


@pytest.mark.parametrize(
    ("report_factory", "mutation"),
    (
        (
            _divergence_report,
            lambda source: source["assignments"][1].update(assignments=["ALTERED_NET"]),
        ),
        (
            _open_outlier_report,
            lambda source: source["assignments"][1].update(assignments=["ALTERED_NET"]),
        ),
        (_all_open_report, lambda source: source.update(value="Other connector")),
    ),
    ids=("changed-peer-assignment", "changed-open-outlier-peer", "changed-source-subject"),
)
def test_same_count_cannot_hide_a_changed_retained_source(report_factory, mutation) -> None:
    payload = report_factory().model_dump(mode="json")
    source = payload["connector_peer_pin_coverage"]["footprint_alias_coverage"]
    source["footprint_peer_pin_candidate_sources"] = [
        *source["footprint_peer_pin_candidate_sources"]
    ]
    mutation(source["footprint_peer_pin_candidate_sources"][0])

    with pytest.raises(
        ValueError,
        match="Generic footprint-peer findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_same_count_cannot_hide_a_changed_finding_message() -> None:
    payload = _divergence_report().model_dump(mode="json")
    finding = next(item for item in payload["findings"] if item["rule_id"] == _DIVERGENCE_RULE_ID)
    finding["message"] += " altered"

    with pytest.raises(
        ValueError,
        match="Generic footprint-peer findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_48_still_requires_generic_rows_and_schema_45_keeps_legacy_validation() -> None:
    current = _divergence_report().model_dump(mode="json")
    alias_coverage = current["connector_peer_pin_coverage"]["footprint_alias_coverage"]
    alias_coverage["footprint_peer_pin_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v46 requires generic footprint-peer candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(current))

    legacy = _divergence_report().model_dump(mode="json")
    legacy["schema_version"] = "45"
    legacy.pop("protocol_candidate_source_scan", None)
    legacy_coverage = legacy["connector_peer_pin_coverage"]["footprint_alias_coverage"]
    legacy_coverage.pop("footprint_peer_pin_candidate_sources")
    restored = DesignLintReport.model_validate_json(json.dumps(legacy))

    assert restored.schema_version == "45"
    assert restored.connector_peer_pin_coverage is not None
    assert (
        restored.connector_peer_pin_coverage.footprint_alias_coverage.footprint_peer_pin_candidate_sources
        is None
    )


def test_schema_46_keeps_generic_open_outlier_count_compatibility() -> None:
    legacy = _open_outlier_report().model_dump(mode="json")
    legacy["schema_version"] = "46"
    legacy.pop("protocol_candidate_source_scan", None)
    coverage = legacy["connector_peer_pin_coverage"]["footprint_alias_coverage"]
    coverage["footprint_peer_pin_candidate_sources"] = [
        source
        for source in coverage["footprint_peer_pin_candidate_sources"]
        if source["rule_id"] != _OPEN_OUTLIER_RULE_ID
    ]
    coverage.pop("generic_open_outlier_finding_count")
    coverage.pop("footprint_named_open_outlier_candidate_sources")

    restored = DesignLintReport.model_validate_json(json.dumps(legacy))

    assert restored.schema_version == "46"
    assert any(finding.rule_id == _OPEN_OUTLIER_RULE_ID for finding in restored.findings)


def test_complete_report_with_no_generic_footprint_candidates_keeps_an_empty_source_tuple() -> None:
    report = lint_report(peer_netlist(assignments=(("GND", "GND"), ("DATA", "DATA"))))

    assert report.connector_peer_pin_coverage is not None
    sources = report.connector_peer_pin_coverage.footprint_alias_coverage
    assert sources.footprint_peer_pin_candidate_sources == ()
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report
