"""Bind generic connector outlier findings to retained report source rows."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.connector_part_id_peer_support import connector_netlist, lint_report
from tests.design_lint_fixtures import coach, peer_connector_pin_assignments

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]

RULE_ID = "connector.peer_pin_assignment_outlier"


def _exact_symbol_report() -> DesignLintReport:
    return evaluate(
        "synthetic-connector-peer-pin-outlier-report",
        coach(peer_connector_pin_assignments()),
        DesignLintPolicy(),
    )


def _part_id_report() -> DesignLintReport:
    return lint_report(
        connector_netlist(
            symbols={"J1": "Synthetic:PortLeft", "J2": "Synthetic:PortRight"},
            part_ids={"J1": "SYNTHETIC-PORT-001", "J2": "synthetic-port-001"},
        )
    )


@pytest.mark.parametrize(
    ("report_factory", "identity_basis", "pins", "outlier_pins"),
    (
        (
            _exact_symbol_report,
            "exact_symbol",
            ("J1.2", "J2.2", "J3.2"),
            ("J3.2",),
        ),
        (_part_id_report, "part_id", ("J1.2", "J2.2"), ("J2.2",)),
    ),
    ids=("exact-symbol", "part-id"),
)
def test_schema_24_retains_and_roundtrips_outlier_source_rows(
    report_factory: Callable[[], DesignLintReport],
    identity_basis: Literal["exact_symbol", "part_id"],
    pins: tuple[str, ...],
    outlier_pins: tuple[str, ...],
) -> None:
    report = report_factory()

    assert report.schema_version == "60"
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    sources = coverage.peer_pin_assignment_outlier_candidate_sources
    assert sources is not None
    assert len(sources) == coverage.peer_pin_outlier_finding_count == 1
    source = sources[0]
    assert source.peer_identity_basis == identity_basis
    assert tuple(item.pin for item in source.assignments) == pins
    assert source.outlier_pins == outlier_pins
    if identity_basis == "part_id":
        assert source.peer_identity == "SYNTHETIC-PORT-001"
        assert source.peer_symbols == ("Synthetic:PortLeft", "Synthetic:PortRight")
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_same_count_cannot_hide_a_changed_retained_assignment() -> None:
    payload = _exact_symbol_report().model_dump(mode="json")
    source = payload["connector_peer_pin_coverage"][
        "peer_pin_assignment_outlier_candidate_sources"
    ][0]
    source["assignments"][0]["assignments"] = ["OTHER_NET"]

    with pytest.raises(
        ValueError,
        match="Connector peer-pin outlier findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_same_count_cannot_hide_a_changed_finding_message() -> None:
    payload = _exact_symbol_report().model_dump(mode="json")
    finding = next(item for item in payload["findings"] if item["rule_id"] == RULE_ID)
    finding["message"] += " altered"

    with pytest.raises(
        ValueError,
        match="Connector peer-pin outlier findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_24_requires_outlier_source_rows_and_schema_23_keeps_count_compatibility() -> None:
    payload = _exact_symbol_report().model_dump(mode="json")
    coverage = payload["connector_peer_pin_coverage"]
    coverage["peer_pin_assignment_outlier_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v24 requires connector peer-pin outlier source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    legacy_payload = _exact_symbol_report().model_dump(mode="json")
    legacy_payload["schema_version"] = "23"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    legacy_coverage = legacy_payload["connector_peer_pin_coverage"]
    legacy_coverage.pop("peer_pin_assignment_outlier_candidate_sources")

    restored = DesignLintReport.model_validate_json(json.dumps(legacy_payload))
    assert restored.schema_version == "23"
    assert restored.connector_peer_pin_coverage is not None
    assert (
        restored.connector_peer_pin_coverage.peer_pin_assignment_outlier_candidate_sources is None
    )


def test_schema_24_rejects_outlier_source_rows_that_disagree_with_the_count() -> None:
    payload = _exact_symbol_report().model_dump(mode="json")
    payload["connector_peer_pin_coverage"]["peer_pin_assignment_outlier_candidate_sources"] = []

    with pytest.raises(
        ValueError,
        match="Connector outlier source rows must match their finding count",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))
