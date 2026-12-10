"""Report-level source binding for CAN peer-reference reviews."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.can_peer_reference_support import can_peer_reference_netlist
from tests.design_lint_fixtures import coach

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


def _report() -> DesignLintReport:
    return evaluate(
        "can-peer-reference-report-binding",
        coach(can_peer_reference_netlist()),
        DesignLintPolicy(),
    )


def test_schema_19_retains_can_pin_sources_and_round_trips() -> None:
    report = _report()

    assert report.schema_version == "60"
    coverage = report.can_peer_reference_coverage
    assert coverage is not None
    assert coverage.candidate_sources is not None
    assert len(coverage.candidate_sources) == 1
    source = coverage.candidate_sources[0]
    assert source.participants == ("U1", "U2")
    assert source.reference_nets == ("GND_A", "GND_B")
    assert tuple(item.reference_pins[0].pin for item in source.endpoints) == ("U1.3", "U2.3")

    restored = DesignLintReport.model_validate_json(report.model_dump_json())
    assert restored == report


def test_can_finding_must_match_complete_retained_projection() -> None:
    report = _report()
    payload = json.loads(report.model_dump_json())
    finding = next(
        item for item in payload["findings"] if item["rule_id"] == "bus.can_peer_reference_review"
    )
    finding["message"] = "The source proves this design has a common reference."

    with pytest.raises(ValueError, match="CAN peer-reference findings must match retained source"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_partial_split_can_report_retains_incomplete_endpoint_sources() -> None:
    source = can_peer_reference_netlist(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_C"},
        incomplete_reference_types=("U3",),
    )
    report = evaluate(
        "can-peer-reference-partial-report-binding",
        coach(source),
        DesignLintPolicy(),
    )
    coverage = report.can_peer_reference_coverage

    assert coverage is not None
    assert coverage.candidate_sources is not None
    assert len(coverage.candidate_sources) == 1
    retained = coverage.candidate_sources[0]
    assert retained.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW"
    assert retained.incomplete_references == ("U3",)
    assert tuple(item.reference for item in retained.endpoints) == ("U1", "U2", "U3")
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_can_candidate_source_must_match_coverage_and_finding_rows() -> None:
    report = _report()
    payload = json.loads(report.model_dump_json())
    source = payload["can_peer_reference_coverage"]["candidate_sources"][0]
    source["endpoints"][0]["reference_net"] = "GND_OTHER"
    source["endpoints"][0]["reference_pins"][0]["net"] = "GND_OTHER"

    with pytest.raises(
        ValueError, match="CAN candidate sources must match retained coverage entries"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_19_requires_sources_and_schema_18_keeps_count_compatibility() -> None:
    report = _report()
    current_payload = json.loads(report.model_dump_json())
    current_payload["can_peer_reference_coverage"].pop("candidate_sources")

    with pytest.raises(
        ValueError,
        match=r"schema v19\+ requires CAN peer-reference candidate sources",
    ):
        DesignLintReport.model_validate_json(json.dumps(current_payload))

    legacy_payload = json.loads(report.model_dump_json())
    legacy_payload["schema_version"] = "18"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    legacy_payload["can_peer_reference_coverage"].pop("candidate_sources")
    restored_legacy = DesignLintReport.model_validate_json(json.dumps(legacy_payload))

    assert restored_legacy.schema_version == "18"
    assert restored_legacy.can_peer_reference_coverage is not None
    assert restored_legacy.can_peer_reference_coverage.candidate_sources is None
