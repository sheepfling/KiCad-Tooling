"""Bind numeric connector peer-open findings to retained native source rows."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_numeric_peer_open import (
    numeric_open_connector_part_id_aliases,
    numeric_open_connector_peers,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]

RULE_ID = "connector.generic_peer_pin_open_outlier"


def _exact_symbol_report() -> DesignLintReport:
    source = numeric_open_connector_peers()
    return evaluate("synthetic-numeric-peer-open-report", coach(source), DesignLintPolicy())


def _part_id_report() -> DesignLintReport:
    source = numeric_open_connector_part_id_aliases()
    return evaluate("synthetic-numeric-part-id-peer-open-report", coach(source), DesignLintPolicy())


@pytest.mark.parametrize(
    ("report_factory", "identity_basis", "pins"),
    (
        (_exact_symbol_report, "exact_symbol", ("J1.2", "J2.2", "J3.2")),
        (_part_id_report, "part_id", ("J1.2", "J2.2", "J3.2")),
    ),
    ids=("exact-symbol", "part-id"),
)
def test_schema_25_retains_numeric_open_source_rows_and_roundtrips(
    report_factory: Callable[[], DesignLintReport],
    identity_basis: Literal["exact_symbol", "part_id"],
    pins: tuple[str, ...],
) -> None:
    report = report_factory()

    assert report.schema_version == "60"
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    sources = coverage.generic_peer_pin_open_outlier_candidate_sources
    assert sources is not None
    assert len(sources) == coverage.generic_peer_pin_open_outlier_finding_count == 1
    source = sources[0]
    assert source.peer_identity_basis == identity_basis
    assert tuple(item.pin for item in source.assignment_rows) == pins
    assert tuple(item.pin for item in source.assignment_rows if not item.assignments) == ("J3.2",)
    assert source.assignment_rows[0].function == "2"
    assert source.assignment_rows[0].electrical_type == "passive"
    assert source.shared_anchors[0].display == "J1.1 / J2.1 / J3.1 -> +3V3"
    if identity_basis == "part_id":
        assert source.peer_identity == "SYNTHETIC-CONNECTOR-PEER"
        assert source.peer_symbols == (
            "Connector_Alias_A",
            "Connector_Alias_B",
        )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_same_count_cannot_hide_a_changed_retained_anchor() -> None:
    payload = _exact_symbol_report().model_dump(mode="json")
    source = payload["connector_peer_pin_coverage"][
        "generic_peer_pin_open_outlier_candidate_sources"
    ][0]
    source["shared_anchors"][0]["net"] = "OTHER_NET"

    with pytest.raises(
        ValueError,
        match="Numeric connector peer-open findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_same_count_cannot_hide_a_changed_finding_message() -> None:
    payload = _exact_symbol_report().model_dump(mode="json")
    finding = next(item for item in payload["findings"] if item["rule_id"] == RULE_ID)
    finding["message"] += " altered"

    with pytest.raises(
        ValueError,
        match="Numeric connector peer-open findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_25_requires_source_rows_and_schema_24_remains_readable() -> None:
    payload = _exact_symbol_report().model_dump(mode="json")
    coverage = payload["connector_peer_pin_coverage"]
    coverage["generic_peer_pin_open_outlier_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v25 requires numeric connector peer-open source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    legacy_payload = _exact_symbol_report().model_dump(mode="json")
    legacy_payload["schema_version"] = "24"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    legacy_coverage = legacy_payload["connector_peer_pin_coverage"]
    legacy_coverage.pop("generic_peer_pin_open_outlier_candidate_sources")

    restored = DesignLintReport.model_validate_json(json.dumps(legacy_payload))
    assert restored.schema_version == "24"
    assert restored.connector_peer_pin_coverage is not None
    assert (
        restored.connector_peer_pin_coverage.generic_peer_pin_open_outlier_candidate_sources is None
    )


def test_source_row_count_must_match_numeric_open_finding_count() -> None:
    payload = _exact_symbol_report().model_dump(mode="json")
    payload["connector_peer_pin_coverage"]["generic_peer_pin_open_outlier_candidate_sources"] = []

    with pytest.raises(
        ValueError, match="Numeric peer-open source rows must match their finding count"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))
