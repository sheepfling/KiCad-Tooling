"""Bind generic connector all-open findings to retained report source rows."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintReport
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_peer_pin_all_open import (
    generic_open_peer_netlist,
    review_generic_peer_pin_policy,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]

RULE_ID = "connector.generic_peer_pin_all_open"


def _report() -> DesignLintReport:
    return evaluate(
        "synthetic-connector-peer-pin-all-open-report",
        coach(generic_open_peer_netlist()),
        review_generic_peer_pin_policy(),
    )


def test_schema_25_retains_and_roundtrips_exact_all_open_source_rows() -> None:
    report = _report()

    assert report.schema_version == "60"
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    sources = coverage.generic_peer_pin_all_open_candidate_sources
    assert sources is not None
    assert len(sources) == coverage.generic_peer_pin_all_open_finding_count == 1
    source = sources[0]
    assert source.identity_basis == "exact_symbol"
    assert source.identity == "Lint:PassiveGenericPort"
    assert tuple(item.pin for item in source.open_pins) == ("J1.2", "J2.2", "J3.2")
    assert all(item.assignments == () for item in source.open_pins)
    assert tuple(item.display for item in source.shared_anchors) == ("J1.1 / J2.1 / J3.1 -> +5V",)
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_source_rows_must_match_all_open_finding_count() -> None:
    payload = _report().model_dump(mode="json")
    payload["connector_peer_pin_coverage"]["generic_peer_pin_all_open_candidate_sources"] = []

    with pytest.raises(
        ValueError, match="Generic all-open source rows must match their finding count"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_same_count_cannot_hide_a_changed_retained_anchor_source() -> None:
    payload = _report().model_dump(mode="json")
    source = payload["connector_peer_pin_coverage"]["generic_peer_pin_all_open_candidate_sources"][
        0
    ]
    source["shared_anchors"][0]["net"] = "OTHER_NET"

    with pytest.raises(
        ValueError,
        match="Generic connector all-open findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_same_count_cannot_hide_a_changed_finding_message() -> None:
    payload = _report().model_dump(mode="json")
    finding = next(item for item in payload["findings"] if item["rule_id"] == RULE_ID)
    finding["message"] += " altered"

    with pytest.raises(
        ValueError,
        match="Generic connector all-open findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_24_requires_all_open_rows_but_schema_22_keeps_count_compatibility() -> None:
    payload = _report().model_dump(mode="json")
    coverage = payload["connector_peer_pin_coverage"]
    coverage["generic_peer_pin_all_open_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v23 requires connector all-open candidate sources",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    legacy_payload = _report().model_dump(mode="json")
    legacy_payload["schema_version"] = "22"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    legacy_coverage = legacy_payload["connector_peer_pin_coverage"]
    legacy_coverage.pop("generic_peer_pin_all_open_candidate_sources")

    restored = DesignLintReport.model_validate_json(json.dumps(legacy_payload))
    assert restored.schema_version == "22"
    assert restored.connector_peer_pin_coverage is not None
    assert restored.connector_peer_pin_coverage.generic_peer_pin_all_open_candidate_sources is None


def test_report_source_cannot_relabel_a_generic_pin_as_a_named_function() -> None:
    payload = _report().model_dump(mode="json")
    source = payload["connector_peer_pin_coverage"]["generic_peer_pin_all_open_candidate_sources"][
        0
    ]
    source["open_pins"][0]["pin_function"] = "GND"

    with pytest.raises(ValueError, match="generic native functions"):
        DesignLintReport.model_validate_json(json.dumps(payload))
