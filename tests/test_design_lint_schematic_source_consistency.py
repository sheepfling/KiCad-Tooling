"""Aggregate report validation for scanned schematic geometry source identity."""

from __future__ import annotations

import json
from typing import Literal, cast

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_status_models import ReportStatusBasis
from kicad_tooling.hwrepo.finding_evidence import FindingEvidence
from kicad_tooling.hwrepo.i2c_address_models import (
    I2cAddressCoverageReport,
    I2cUnmappedResponderCoverage,
)
from kicad_tooling.hwrepo.schematic_geometry_models import (
    SchematicGeometryCoverage,
    SchematicGeometrySourceBinding,
)
from kicad_tooling.hwrepo.schematic_geometry_source import source_tree_sha256
from kicad_tooling.hwrepo.source_state_models import PathDigestInventory

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.schematic_lint]

_ROOT_PATH = "projects/controller/kicad/controller.kicad_sch"
_CHILD_PATH = "projects/controller/kicad/power.kicad_sch"
_UNRELATED_PATH = "projects/controller/kicad/controller.kicad_pro"
_ROOT_SHA256 = "a" * 64
_CHILD_SHA256 = "b" * 64
_UNRELATED_SHA256 = "c" * 64
_NETLIST_SHA256 = "d" * 64
_I2C_MAP_SHA256 = "f" * 64
_STALE_SHA256 = "e" * 64


def _coverage(
    *,
    source_hashes: PathDigestInventory,
    netlist_sha256: str = _NETLIST_SHA256,
    tree_sha256: str | None = None,
    finding_count: int = 0,
) -> SchematicGeometryCoverage:
    bindings = tuple(
        SchematicGeometrySourceBinding(
            source_path=path,
            source_sha256=source_sha256,
            sheet_instance_path=instance_path,
            sheet_path=sheet_path,
        )
        for path, source_sha256, instance_path, sheet_path in (
            (_ROOT_PATH, source_hashes[_ROOT_PATH], "/", ()),
            (_CHILD_PATH, source_hashes[_CHILD_PATH], "/root/power-a", ("Power A",)),
            (_CHILD_PATH, source_hashes[_CHILD_PATH], "/root/power-b", ("Power B",)),
        )
    )
    unique_hashes = {_ROOT_PATH: source_hashes[_ROOT_PATH], _CHILD_PATH: source_hashes[_CHILD_PATH]}
    return SchematicGeometryCoverage(
        status="COMPLETE",
        mode="review",
        source_path=_ROOT_PATH,
        source_sha256=source_hashes[_ROOT_PATH],
        source_tree_sha256=tree_sha256 or source_tree_sha256(unique_hashes),
        source_bindings=bindings,
        netlist_sha256=netlist_sha256,
        kicad_version="10.0.5",
        finding_count=finding_count,
    )


def _report(
    coverage: SchematicGeometryCoverage,
    *,
    source_hashes: PathDigestInventory,
    netlist_sha256: str | None = _NETLIST_SHA256,
    findings: tuple[DesignLintFinding, ...] = (),
    schema_version: Literal["12", "31"] = "12",
    status_basis: ReportStatusBasis | None = None,
    i2c_address_coverage: I2cAddressCoverageReport | None = None,
) -> DesignLintReport:
    return DesignLintReport(
        schema_version=schema_version,
        status="PASS",
        project_id="controller",
        source_hashes=source_hashes,
        netlist_sha256=netlist_sha256,
        schematic_geometry=coverage,
        findings=findings,
        status_basis=status_basis,
        i2c_address_coverage=i2c_address_coverage or I2cAddressCoverageReport(),
    )


def _geometry_finding() -> DesignLintFinding:
    rule_id: Literal["schematic.wire_end_on_pin_line"] = "schematic.wire_end_on_pin_line"
    subject = "R1.1 wire endpoint"
    evidence = cast(FindingEvidence, {"schematic_sha256": (_ROOT_SHA256,)})
    return DesignLintFinding(
        rule_id=rule_id,
        fingerprint=finding_fingerprint(rule_id=rule_id, subject=subject, evidence=evidence),
        subject=subject,
        message="Wire endpoint is near a pin line",
        evidence=evidence,
        mode="off",
        disposition="RULE_OFF",
    )


def _current_schema_i2c_coverage() -> I2cAddressCoverageReport:
    return I2cAddressCoverageReport(
        status="COMPLETE",
        map_sha256=_I2C_MAP_SHA256,
        netlist_sha256=_NETLIST_SHA256,
        unmapped_responder_coverage=I2cUnmappedResponderCoverage(
            status="COMPLETE",
            address_map_sha256=_I2C_MAP_SHA256,
            netlist_sha256=_NETLIST_SHA256,
        ),
    )


def test_aggregate_report_rejects_stale_schematic_root_source() -> None:
    scanned_sources = {_ROOT_PATH: _STALE_SHA256, _CHILD_PATH: _CHILD_SHA256}
    coverage = _coverage(source_hashes=scanned_sources)
    current_report_sources = {_ROOT_PATH: _ROOT_SHA256, _CHILD_PATH: _CHILD_SHA256}

    with pytest.raises(ValueError, match="root source"):
        _report(coverage, source_hashes=current_report_sources)


def test_aggregate_report_rejects_stale_child_source_binding() -> None:
    scanned_sources = {_ROOT_PATH: _ROOT_SHA256, _CHILD_PATH: _STALE_SHA256}
    coverage = _coverage(source_hashes=scanned_sources)
    current_report_sources = {_ROOT_PATH: _ROOT_SHA256, _CHILD_PATH: _CHILD_SHA256}

    with pytest.raises(ValueError, match="source bindings must match"):
        _report(coverage, source_hashes=current_report_sources)


def test_aggregate_report_rejects_wrong_schematic_source_tree_digest() -> None:
    current_sources = {_ROOT_PATH: _ROOT_SHA256, _CHILD_PATH: _CHILD_SHA256}
    coverage = _coverage(source_hashes=current_sources, tree_sha256=_STALE_SHA256)

    with pytest.raises(ValueError, match="source-tree digest"):
        _report(coverage, source_hashes=current_sources)


def test_aggregate_report_rejects_schematic_coverage_from_another_netlist() -> None:
    current_sources = {_ROOT_PATH: _ROOT_SHA256, _CHILD_PATH: _CHILD_SHA256}
    coverage = _coverage(source_hashes=current_sources, netlist_sha256=_STALE_SHA256)

    with pytest.raises(ValueError, match="native netlist"):
        _report(coverage, source_hashes=current_sources)


def test_aggregate_report_accepts_matching_reused_sheet_source_and_unrelated_files() -> None:
    current_sources = {
        _ROOT_PATH: _ROOT_SHA256,
        _CHILD_PATH: _CHILD_SHA256,
        _UNRELATED_PATH: _UNRELATED_SHA256,
    }
    schematic_sources = {_ROOT_PATH: _ROOT_SHA256, _CHILD_PATH: _CHILD_SHA256}
    coverage = _coverage(source_hashes=schematic_sources)

    report = _report(coverage, source_hashes=current_sources)

    assert report.schematic_geometry.source_tree_sha256 == source_tree_sha256(schematic_sources)
    assert len(report.schematic_geometry.source_bindings) == 3


def test_unscanned_geometry_states_do_not_require_current_source_identity() -> None:
    disabled = SchematicGeometryCoverage(status="DISABLED", mode="off")
    blocked = SchematicGeometryCoverage(status="BLOCKED", mode="review", issue="No native scan")

    assert _report(disabled, source_hashes={}).schematic_geometry.status == "DISABLED"
    assert (
        _report(blocked, source_hashes={}, netlist_sha256=None).schematic_geometry.status
        == "BLOCKED"
    )


def test_scanned_geometry_finding_count_matches_report_rows() -> None:
    current_sources = {_ROOT_PATH: _ROOT_SHA256, _CHILD_PATH: _CHILD_SHA256}
    coverage = _coverage(source_hashes=current_sources, finding_count=1)

    report = _report(
        coverage,
        source_hashes=current_sources,
        findings=(_geometry_finding(),),
        schema_version="31",
        status_basis=ReportStatusBasis(),
        i2c_address_coverage=_current_schema_i2c_coverage(),
    )

    assert report.schematic_geometry.finding_count == 1


@pytest.mark.parametrize("mutation", ("count", "finding"))
def test_scanned_geometry_count_cannot_hide_a_report_row_mismatch(mutation: str) -> None:
    current_sources = {_ROOT_PATH: _ROOT_SHA256, _CHILD_PATH: _CHILD_SHA256}
    coverage = _coverage(source_hashes=current_sources, finding_count=1)
    payload = _report(
        coverage,
        source_hashes=current_sources,
        findings=(_geometry_finding(),),
        schema_version="31",
        status_basis=ReportStatusBasis(),
        i2c_address_coverage=_current_schema_i2c_coverage(),
    ).model_dump(mode="json")
    if mutation == "count":
        payload["schematic_geometry"]["finding_count"] = 0
    else:
        payload["findings"] = []

    with pytest.raises(
        ValueError,
        match="Schematic geometry finding count must match report findings",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))
