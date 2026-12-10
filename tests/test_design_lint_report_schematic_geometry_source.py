"""Current design-lint reports retain replayable schematic geometry evidence."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_schematic_geometry import schematic_geometry_candidates
from kicad_tooling.hwrepo.finding_evidence import freeze_finding_evidence
from kicad_tooling.hwrepo.models import DesignLintPolicy, NetlistContract
from kicad_tooling.hwrepo.schematic_geometry import (
    SchematicGeometryScan,
    scan_schematic_geometry_tree,
    scan_wire_ends_on_pin_lines,
)
from kicad_tooling.hwrepo.schematic_geometry_report_source_projection import (
    capture_schematic_geometry_report_source,
    restore_schematic_geometry_scan,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.schematic_geometry_fixtures import (
    free_text_anchor_fixture,
    free_text_objects_fixture,
    free_text_symbol_body_fixture,
    free_text_wire_fixture,
    symbol_body_wire_fixture,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
]

_FIXTURE = Path(__file__).parent / "fixtures/design_lint/near-miss-pin-line.kicad_sch"
_GEOMETRY_FIXTURES = Path(__file__).parent / "fixtures/design_lint"


def _report(*, source_bytes: bytes | None = None) -> DesignLintReport:
    source_path = "tests/fixtures/design_lint/near-miss-pin-line.kicad_sch"
    scan = scan_wire_ends_on_pin_lines(
        _FIXTURE.read_bytes() if source_bytes is None else source_bytes,
        source_path=source_path,
        kicad_version="10.0.6",
        unconnected_pins=frozenset({"R1.1"}),
    )
    source_hashes = {binding.source_path: binding.source_sha256 for binding in scan.source_bindings}
    native = coach(
        NetlistContract(components={}, nets={"unconnected-(R1-Pad1)": ("R1.1",)})
    ).model_copy(update={"project_id": "synthetic-geometry-report", "source_hashes": source_hashes})
    return evaluate(
        "synthetic-geometry-report",
        native,
        DesignLintPolicy(),
        schematic_geometry=scan,
    )


def test_schema_34_retains_and_reconstructs_schematic_geometry_sources() -> None:
    report = _report()

    assert report.schema_version == "60"
    assert report.schematic_geometry_source is not None
    source = report.schematic_geometry_source
    assert source.source_path == report.schematic_geometry.source_path
    assert source.source_sha256 == report.schematic_geometry.source_sha256
    assert source.netlist_sha256 == report.netlist_sha256
    assert len(source.findings) == 1
    restored = restore_schematic_geometry_scan(source)
    assert capture_schematic_geometry_report_source(restored, report.netlist_sha256) == source
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_tree_report_source_recognizes_root_by_empty_sheet_path() -> None:
    scan = scan_schematic_geometry_tree(
        {_FIXTURE.name: _FIXTURE.read_bytes()},
        root_path=_FIXTURE.name,
        project_directory=".",
        project_name="synthetic-geometry-report",
        kicad_version="10.0.6",
        unconnected_pins=frozenset({"R1.1"}),
    )

    source = capture_schematic_geometry_report_source(scan, "a" * 64)

    assert source is not None
    root = next(item for item in source.source_bindings if item.sheet_path == ())
    assert root.source_path == scan.source_path
    assert root.source_sha256 == scan.source_sha256
    assert root.sheet_instance_path == scan.source_bindings[0].sheet_instance_path
    assert root.sheet_instance_path != "/"


def test_typed_report_source_round_trips_all_schematic_geometry_rules() -> None:
    def scan_file(
        filename: str,
        pins: frozenset[str] = frozenset(),
    ) -> SchematicGeometryScan:
        return scan_wire_ends_on_pin_lines(
            (_GEOMETRY_FIXTURES / filename).read_bytes(),
            source_path=f"tests/fixtures/design_lint/{filename}",
            kicad_version="10.0.6",
            unconnected_pins=pins,
        )

    def scan_bytes(source: bytes, name: str) -> SchematicGeometryScan:
        return scan_wire_ends_on_pin_lines(
            source,
            source_path=f"synthetic/{name}.kicad_sch",
            kicad_version="10.0.6",
            unconnected_pins=frozenset(),
        )

    scans = (
        scan_file("near-miss-pin-line.kicad_sch", frozenset({"R1.1"})),
        scan_file("pin-on-wire-middle-no-junction.kicad_sch", frozenset({"R1.1"})),
        scan_file("wire-end-near-pin-tip.kicad_sch", frozenset({"R1.1"})),
        scan_file("label-near-wire-endpoint.kicad_sch"),
        scan_file("unmarked-orthogonal-crossing.kicad_sch"),
        scan_file("t-junction/fault-no-junction.kicad_sch", frozenset({"R1.2"})),
        scan_bytes(free_text_anchor_fixture((25.4, 25.4), (25.4, 25.4)), "text-anchors"),
        scan_bytes(
            free_text_objects_fixture(
                "LONG_LABEL_ALPHA", (25.4, 25.4), "LONG_LABEL_BETA", (29.0, 25.4)
            ),
            "text-overlap",
        ),
        scan_bytes(free_text_wire_fixture("WIRE CROSSING FAULT", (88.9, 71.12)), "text-wire"),
        scan_bytes(free_text_symbol_body_fixture(), "text-body"),
        scan_bytes(symbol_body_wire_fixture(), "wire-body"),
    )
    expected_rules = {
        "schematic.wire_end_on_pin_line",
        "schematic.pin_tip_on_wire_interior",
        "schematic.wire_endpoint_near_pin_tip",
        "schematic.label_near_wire_endpoint",
        "schematic.unmarked_wire_crossing",
        "schematic.unmarked_t_junction",
        "schematic.coincident_text_anchors",
        "schematic.free_text_overlap",
        "schematic.free_text_over_wire",
        "schematic.free_text_over_symbol_body",
        "schematic.wire_through_symbol_body",
    }

    observed_rules = {
        candidate.rule_id for scan in scans for candidate in schematic_geometry_candidates(scan)
    }
    assert observed_rules == expected_rules
    for scan in scans:
        source = capture_schematic_geometry_report_source(scan, "a" * 64)
        assert source is not None
        assert restore_schematic_geometry_scan(source) == scan


def test_schema_34_requires_source_rows_while_schema_33_remains_readable() -> None:
    payload = json.loads(_report().model_dump_json())
    del payload["schematic_geometry_source"]

    with pytest.raises(
        ValueError,
        match="Design-lint schema v34 requires schematic geometry source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    payload["schema_version"] = "33"
    payload.pop("protocol_candidate_source_scan", None)
    legacy = DesignLintReport.model_validate_json(json.dumps(payload))
    assert legacy.schema_version == "33"
    assert legacy.schematic_geometry_source is None


def test_recomputed_finding_fingerprint_cannot_hide_geometry_evidence_drift() -> None:
    payload = json.loads(_report().model_dump_json())
    row = next(
        finding
        for finding in payload["findings"]
        if finding["rule_id"] == "schematic.wire_end_on_pin_line"
    )
    evidence = dict(
        freeze_finding_evidence({key: tuple(values) for key, values in row["evidence"].items()})
    )
    evidence["pin_tip_mm"] = ("76.200000,71.110000",)
    row["evidence"] = {key: list(values) for key, values in evidence.items()}
    row["fingerprint"] = finding_fingerprint(
        rule_id=row["rule_id"],
        subject=row["subject"],
        evidence=freeze_finding_evidence(evidence),
    )

    with pytest.raises(
        ValueError,
        match="Schematic geometry findings must match retained typed source observations",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_reconciliation_tracks_schematic_geometry_source_changes() -> None:
    baseline = _report()
    changed_source = _FIXTURE.read_bytes().replace(b"72.39", b"72.38", 1)
    current = _report(source_bytes=changed_source)

    reconciliation = reconcile_design_lint_reports(baseline, current)

    assert "schematic_geometry_source" in {
        item.report_field for item in reconciliation.evidence_changes
    }
