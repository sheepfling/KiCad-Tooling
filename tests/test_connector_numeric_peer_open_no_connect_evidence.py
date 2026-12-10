"""Source-bound no-connect evidence for numeric connector peer-open findings."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_numeric_peer_open_outliers import (
    generic_numeric_connector_peer_pin_open_outliers,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_connector_no_connect_evidence import (
    bind_schematic_no_connect_markers_to_peer_findings,
    source_bound_schematic_no_connect_markers,
)
from kicad_tooling.hwrepo.design_lint_schematic_coverage import (
    SchematicGeometryRuleModeSelection,
    schematic_geometry_coverage,
)
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.schematic_geometry import scan_schematic_geometry_tree
from kicad_tooling.hwrepo.schematic_geometry_models import SchematicGeometryCoverage
from kicad_tooling.hwrepo.schematic_geometry_no_connect_types import SchematicNoConnectPin
from kicad_tooling.hwrepo.schematic_geometry_types import (
    SCHEMATIC_GEOMETRY_RULE_IDS,
    SchematicGeometryScan,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_numeric_peer_open import (
    numeric_peer_open_fixture_contracts,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.schematic_lint,
]

RULE_ID = "connector.generic_peer_pin_open_outlier"


def _native_fixture_no_connect_scan() -> tuple[bytes, SchematicGeometryScan]:
    fixture = (
        Path(__file__).parent
        / "fixtures"
        / "design_lint"
        / "connector-numeric-peer-open-native"
        / "no-connect-ambiguity.kicad_sch"
    )
    source = fixture.read_bytes()
    scan = scan_schematic_geometry_tree(
        {fixture.name: source},
        root_path=fixture.name,
        project_directory=".",
        project_name="synthetic-peer-pin-assignment",
        kicad_version="10.0.5",
        unconnected_pins=frozenset({"J2.1"}),
    )
    return source, scan


def _source_bound_no_connect_coverage(
    scan: SchematicGeometryScan,
) -> SchematicGeometryCoverage:
    mode_selection = SchematicGeometryRuleModeSelection(
        configured=True,
        by_rule={rule_id: "review" for rule_id in SCHEMATIC_GEOMETRY_RULE_IDS},
    )
    return schematic_geometry_coverage(scan, "a" * 64, mode_selection)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_bound_no_connect_marker_is_visible_on_open_peer_finding() -> None:
    source_bytes, scan = _native_fixture_no_connect_scan()
    observed = numeric_peer_open_fixture_contracts()["numeric-peer-open-no-connect-ambiguity"]
    coach_report = coach(observed).model_copy(
        update={"source_hashes": {scan.source_path: scan.source_sha256}}
    )
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic connector peer evidence regression",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Synthetic source-bound geometry evidence regression",
            ),
        )
    )
    report = evaluate(
        "synthetic-ports",
        coach_report,
        policy,
        schematic_geometry=scan,
    )
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1, (
        f"status={report.status}; issues={report.issues}; "
        f"geometry_status={report.schematic_geometry.status}"
    )
    (finding,) = findings

    assert report.status == "REVIEW"
    assert report.schematic_geometry.status in {"COMPLETE", "PARTIAL"}
    assert (
        source_bound_schematic_no_connect_markers(scan, report.schematic_geometry)
        == scan.no_connect_markers
    )
    assert finding.disposition == "OPEN"
    assert finding.evidence["J2.1"] == ()
    expected_marker = (
        "J2.1: KiCad no_connect marker c0000000-0000-4000-8000-000000000001 at "
        "(106.680, 104.140) mm in no-connect-ambiguity.kicad_sch "
        "[sheet instance /00000000-0000-4000-8000-000000000001; SHA-256 "
        f"{hashlib.sha256(source_bytes).hexdigest()}]; review only"
    )
    assert finding.evidence["schematic_no_connect_markers"] == (expected_marker,)
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    sources = coverage.generic_peer_pin_open_outlier_candidate_sources
    assert sources is not None and len(sources) == 1
    (source_marker,) = sources[0].schematic_no_connect_markers
    assert source_marker.pin == "J2.1"
    assert source_marker.source_path == scan.source_path
    assert source_marker.source_sha256 == scan.source_sha256
    assert source_marker.point_mm == scan.no_connect_markers[0].point_mm


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_ambiguous_or_unmatched_marker_does_not_attach_or_suppress_finding() -> None:
    _source_bytes, scan = _native_fixture_no_connect_scan()
    observed = numeric_peer_open_fixture_contracts()["numeric-peer-open-no-connect-ambiguity"]
    (candidate,) = generic_numeric_connector_peer_pin_open_outliers(observed)
    marker = scan.no_connect_markers[0]
    ambiguous_marker = replace(
        marker,
        matched_pins=(
            SchematicNoConnectPin(
                reference="J1",
                number="1",
                symbol_uuid="00000000-0000-4000-8000-000000000002",
                pin_uuid="00000000-0000-4000-8000-000000000003",
            ),
            *marker.matched_pins,
        ),
    )
    unmatched_marker = replace(marker, matched_pins=())

    (ambiguous_result,) = bind_schematic_no_connect_markers_to_peer_findings(
        (candidate,), (ambiguous_marker,)
    )
    unmatched_result = bind_schematic_no_connect_markers_to_peer_findings(
        (candidate,), (unmatched_marker,)
    )

    assert ambiguous_result is candidate
    assert unmatched_result == (candidate,)
    assert candidate.rule_id == RULE_ID
    assert "schematic_no_connect_markers" not in candidate.evidence


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_marker_evidence_requires_matching_source_bound_geometry_coverage() -> None:
    _source_bytes, scan = _native_fixture_no_connect_scan()
    coverage = _source_bound_no_connect_coverage(scan)

    assert source_bound_schematic_no_connect_markers(scan, coverage) == scan.no_connect_markers
    assert source_bound_schematic_no_connect_markers(scan, SchematicGeometryCoverage()) == ()
    assert (
        source_bound_schematic_no_connect_markers(
            scan,
            coverage.model_copy(update={"source_sha256": "b" * 64}),
        )
        == ()
    )
