"""Report-level source binding for mapped RS-485 peer-reference reviews."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_policy_indexes import DesignLintPolicyIndexes
from kicad_tooling.hwrepo.design_lint_report_rs485_peer_reference_validation import (
    validate_rs485_peer_reference_findings,
)
from kicad_tooling.hwrepo.design_lint_rule_mode_index import DesignLintRuleModeIndex
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from kicad_tooling.hwrepo.rs485_peer_reference_coverage import rs485_peer_reference_coverage
from kicad_tooling.hwrepo.rs485_peer_reference_scan import scan_rs485_peer_references
from tests.design_lint_fixtures import coach
from tests.rs485_peer_reference_support import (
    evaluate_rs485_peer_reference,
    rs485_peer_reference_fixture,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


def _report(
    *,
    reference_nets: dict[str, str] | None = None,
    incomplete_references: tuple[str, ...] = (),
) -> DesignLintReport:
    _, context, source = rs485_peer_reference_fixture(
        reference_nets=reference_nets,
        incomplete_references=incomplete_references,
    )
    return evaluate_rs485_peer_reference(
        "rs485-peer-reference-report-binding",
        coach(source),
        DesignLintPolicy(),
        context=context,
        electrical_contract_source_identity=context.source_identity,
    )


def test_current_schema_retains_rs485_pin_sources_and_round_trips() -> None:
    report = _report(reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"})

    assert report.schema_version == "60"
    coverage = report.rs485_peer_reference_coverage
    assert coverage is not None
    assert coverage.candidate_sources is not None
    assert len(coverage.candidate_sources) == 1
    source = coverage.candidate_sources[0]
    assert (source.bus_id, source.pair_id) == ("field-bus", "pair-a")
    assert source.participants == ("U1", "U2", "U3")
    assert source.reference_nets == ("GND_A", "GND_B")
    assert source.endpoints[0].endpoint_id == "endpoint-u1"
    assert source.endpoints[0].line_1_pin == "U1.1"
    assert source.endpoints[0].line_1_net == "RS485_A"
    assert source.endpoints[0].line_2_pin == "U1.2"
    assert source.endpoints[0].line_2_net == "RS485_B"
    assert source.endpoints[0].reference_pins[0].pin == "U1.5"
    assert source.endpoints[0].reference_pins[0].net == "GND_A"
    assert source.endpoints[0].reference_pins[0].expected_net == "GND_A"
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_rs485_finding_must_match_the_complete_retained_projection() -> None:
    report = _report(reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"})
    payload = json.loads(report.model_dump_json())
    finding = next(
        item for item in payload["findings"] if item["rule_id"] == "bus.rs485_peer_reference_review"
    )
    finding["message"] = "The report proves a common reference."

    with pytest.raises(
        ValueError, match="RS-485 peer-reference findings must match retained source"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_candidate_sources_must_match_retained_coverage_entries() -> None:
    report = _report(reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"})
    payload = json.loads(report.model_dump_json())
    payload["rs485_peer_reference_coverage"]["entries"][0]["participants"][0] = "U9"

    with pytest.raises(
        ValueError,
        match="RS-485 candidate sources must match retained coverage entries",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_partial_split_candidate_retains_incomplete_endpoint_pin_sources() -> None:
    report = _report(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_C"},
        incomplete_references=("U3",),
    )

    coverage = report.rs485_peer_reference_coverage
    assert coverage is not None
    assert coverage.candidate_sources is not None
    source = coverage.candidate_sources[0]
    assert source.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW"
    assert source.incomplete_references == ("U3",)
    assert source.endpoints[2].reference == "U3"
    assert source.endpoints[2].reference_pins[0].net is None
    assert source.endpoints[2].reference_pins[0].expected_net == "GND_C"
    assert source.endpoints[2].reference_issue is not None
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_component_peer_coverage_suppresses_duplicate_rs485_candidate() -> None:
    _, context, netlist = rs485_peer_reference_fixture(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"}
    )
    scan = scan_rs485_peer_references(context, netlist)
    policy = DesignLintPolicy()
    coverage = rs485_peer_reference_coverage(
        scan,
        DesignLintRuleModeIndex(rule_catalog(), DesignLintPolicyIndexes(policy)),
        "a" * 64,
        candidate_keys=frozenset(),
    )

    assert coverage.split_reference_pair_count == 1
    assert coverage.candidate_group_count == 0
    assert coverage.component_peer_covered_pair_count == 1
    assert coverage.candidate_sources == ()
    assert coverage.entries[0].disposition == "COMPONENT_PEER_REVIEW_COVERS"
    validate_rs485_peer_reference_findings(
        coverage,
        (),
        "a" * 64,
        complete=True,
        require_source_rows=True,
    )


def test_schema_20_requires_rs485_sources_and_schema_19_remains_compatible() -> None:
    report = _report(reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"})
    current_payload = json.loads(report.model_dump_json())
    current_payload["rs485_peer_reference_coverage"].pop("candidate_sources")

    with pytest.raises(
        ValueError,
        match=r"schema v20\+ requires RS-485 peer-reference candidate sources",
    ):
        DesignLintReport.model_validate_json(json.dumps(current_payload))

    legacy_payload = json.loads(report.model_dump_json())
    legacy_payload["schema_version"] = "19"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    legacy_payload["rs485_peer_reference_coverage"].pop("candidate_sources")
    restored_legacy = DesignLintReport.model_validate_json(json.dumps(legacy_payload))

    assert restored_legacy.schema_version == "19"
    assert restored_legacy.rs485_peer_reference_coverage is not None
    assert restored_legacy.rs485_peer_reference_coverage.candidate_sources is None
