"""Report-level source binding for SPI shared-clock peer-reference reviews."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_policy_indexes import DesignLintPolicyIndexes
from kicad_tooling.hwrepo.design_lint_report_spi_peer_reference_validation import (
    validate_spi_peer_reference_findings,
)
from kicad_tooling.hwrepo.design_lint_rule_mode_index import DesignLintRuleModeIndex
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from kicad_tooling.hwrepo.spi_peer_reference_coverage import spi_peer_reference_coverage
from kicad_tooling.hwrepo.spi_peer_reference_scan import scan_spi_peer_references
from tests.design_lint_fixtures import coach
from tests.spi_peer_reference_support import spi_peer_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


def _report(
    *,
    reference_nets: dict[str, str] | None = None,
    incomplete_reference_types: tuple[str, ...] = (),
) -> DesignLintReport:
    netlist = spi_peer_netlist(
        reference_nets=reference_nets,
        incomplete_reference_types=incomplete_reference_types,
    )
    return evaluate("spi-peer-reference-report-binding", coach(netlist), DesignLintPolicy())


def test_schema_21_retains_spi_clock_and_reference_pin_sources() -> None:
    report = _report(reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"})

    assert report.schema_version == "60"
    coverage = report.spi_peer_reference_coverage
    assert coverage is not None
    assert coverage.candidate_sources is not None
    assert len(coverage.candidate_sources) == 1
    source = coverage.candidate_sources[0]
    assert source.clock_net == "SPI_SCK"
    assert source.participants == ("U1", "U2", "U3")
    assert source.reference_nets == ("GND_A", "GND_B")
    assert source.endpoints[0].clock_pin == "U1.1"
    assert source.endpoints[0].clock_type == "output"
    assert source.endpoints[0].reference_pins[0].pin == "U1.3"
    assert source.endpoints[0].reference_pins[0].function == "GND"
    assert source.endpoints[0].reference_pins[0].electrical_type == "power_in"
    assert source.endpoints[0].reference_pins[0].net == "GND_A"
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_spi_finding_must_match_the_complete_retained_projection() -> None:
    report = _report()
    payload = json.loads(report.model_dump_json())
    finding = next(
        item for item in payload["findings"] if item["rule_id"] == "bus.spi_peer_reference_review"
    )
    finding["message"] = "The report proves that these references must be bonded."

    with pytest.raises(
        ValueError, match="SPI peer-reference findings must match retained source rows"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_spi_source_pin_changes_cannot_preserve_a_matching_candidate_count() -> None:
    report = _report()
    payload = json.loads(report.model_dump_json())
    payload["spi_peer_reference_coverage"]["candidate_sources"][0]["endpoints"][0]["clock_pin"] = (
        "U1.9"
    )

    with pytest.raises(
        ValueError, match="SPI peer-reference findings must match retained source rows"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_spi_candidate_sources_must_match_the_coverage_entry() -> None:
    report = _report()
    payload = json.loads(report.model_dump_json())
    payload["spi_peer_reference_coverage"]["candidate_sources"][0]["endpoints"][0][
        "reference_net"
    ] = "GND_OTHER"
    payload["spi_peer_reference_coverage"]["candidate_sources"][0]["endpoints"][0][
        "reference_pins"
    ][0]["net"] = "GND_OTHER"

    with pytest.raises(ValueError, match="SPI candidate sources must match retained coverage"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_partial_spi_split_retains_the_incomplete_endpoint() -> None:
    report = _report(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_C"},
        incomplete_reference_types=("U3",),
    )
    coverage = report.spi_peer_reference_coverage

    assert coverage is not None
    assert coverage.candidate_sources is not None
    source = coverage.candidate_sources[0]
    assert source.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW"
    assert source.incomplete_references == ("U3",)
    assert source.endpoints[2].reference_net is None
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_component_peer_coverage_has_no_spi_candidate_source_row() -> None:
    policy = DesignLintPolicy()
    scan = scan_spi_peer_references(spi_peer_netlist())
    coverage = spi_peer_reference_coverage(
        scan,
        DesignLintRuleModeIndex(rule_catalog(), DesignLintPolicyIndexes(policy)),
        "a" * 64,
        candidate_clock_keys=frozenset(),
    )

    assert coverage.candidate_group_count == 0
    assert coverage.component_peer_covered_bus_count == 1
    assert coverage.candidate_sources == ()
    validate_spi_peer_reference_findings(
        coverage,
        (),
        "a" * 64,
        complete=True,
        require_source_rows=True,
    )


def test_schema_21_requires_spi_sources_and_schema_20_remains_readable() -> None:
    report = _report()
    current_payload = json.loads(report.model_dump_json())
    current_payload["spi_peer_reference_coverage"].pop("candidate_sources")

    with pytest.raises(
        ValueError,
        match=r"schema v21\+ requires SPI peer-reference candidate sources",
    ):
        DesignLintReport.model_validate_json(json.dumps(current_payload))

    legacy_payload = json.loads(report.model_dump_json())
    legacy_payload["schema_version"] = "20"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    legacy_payload["spi_peer_reference_coverage"].pop("candidate_sources")
    restored_legacy = DesignLintReport.model_validate_json(json.dumps(legacy_payload))

    assert restored_legacy.schema_version == "20"
    assert restored_legacy.spi_peer_reference_coverage is not None
    assert restored_legacy.spi_peer_reference_coverage.candidate_sources is None
