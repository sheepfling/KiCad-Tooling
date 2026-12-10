"""Saved PCB measurement reports replay their typed finding projection."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_pcb_measurement_candidates import (
    pcb_measurement_coverage_candidates,
)
from kicad_tooling.hwrepo.design_lint_report_pcb_measurement_validation import (
    validate_pcb_measurement_findings,
)
from kicad_tooling.hwrepo.design_lint_report_status_validation import ReportSchemaVersion
from kicad_tooling.hwrepo.pcb_decoupling_models import PcbDecouplingCoverageReport
from kicad_tooling.hwrepo.pcb_protection_path_models import PcbProtectionPathCoverageReport
from kicad_tooling.hwrepo.pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from kicad_tooling.hwrepo.pcb_thermal_via_models import PcbThermalViaCoverageReport
from kicad_tooling.hwrepo.pcb_thermal_vias import pcb_thermal_via_entries
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthCoverageReport
from tests import pcb_decoupling_support as decoupling
from tests import pcb_thermal_vias_support as thermal_vias
from tests import test_pcb_protection_path as protection
from tests import test_pcb_track_width as track_width
from tests.design_lint_fixtures import pcb_reference_planes as reference_plane

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_RULE_IDS = frozenset(
    {
        "pcb.decoupling_proximity",
        "pcb.protection_entry_path",
        "pcb.minimum_track_width",
        "pcb.reference_plane_coverage",
        "pcb.thermal_via_coverage",
    }
)


@dataclass(frozen=True, slots=True)
class _MeasurementCoverage:
    decoupling: PcbDecouplingCoverageReport
    protection_path: PcbProtectionPathCoverageReport
    track_width: PcbTrackWidthCoverageReport
    reference_plane: PcbReferencePlaneCoverageReport
    thermal_via: PcbThermalViaCoverageReport


def _coverage() -> _MeasurementCoverage:
    decoupling_spec = decoupling.mapping(decoupling.requirement(maximum_um=None))
    decoupling_report = decoupling.coverage_report(
        decoupling_spec,
        decoupling.snapshot(),
        netlist_sha256="f" * 64,
    )

    protection_spec = protection.mapping(protection.requirement(max_entry_distance_um=99))
    protection_report = protection.coverage_report(
        protection_spec,
        protection.snapshot(entry_distance_nm=100_000),
    )

    track_spec = track_width.mapping(track_width.requirement(minimum_um=251))
    track_report = track_width.coverage(
        track_spec,
        track_width.snapshot(track_width.track("001", "VDD", 250_000)),
    )

    plane_spec = reference_plane.mapping(reference_plane.requirement(minimum_fraction=0.9))
    plane_snapshot = reference_plane.snapshot(
        reference_plane.track("1"),
        zones=(
            reference_plane.zone(
                reference_plane.ZONE_GND,
                outline=((0, 0), (5_000_000, 0), (5_000_000, 10_000_000), (0, 10_000_000)),
            ),
        ),
    )
    plane_report = reference_plane.report(plane_spec, plane_snapshot)

    thermal_spec = thermal_vias.mapping()
    thermal_snapshot = thermal_vias.snapshot(())
    thermal_entry = pcb_thermal_via_entries(thermal_spec, thermal_snapshot)
    thermal_report = PcbThermalViaCoverageReport(
        status="INCOMPLETE",
        mode="review",
        map_sha256="d" * 64,
        board_path="projects/synthetic/thermal.kicad_pcb",
        board_sha256=thermal_snapshot.board_sha256,
        snapshot_path="build/design-lint/thermal-snapshot.json",
        snapshot_sha256="e" * 64,
        probe_sha256=thermal_snapshot.probe_sha256,
        kicad_version=thermal_snapshot.kicad_version,
        image=thermal_snapshot.image,
        netlist_sha256="f" * 64,
        entries=thermal_entry,
    )
    return _MeasurementCoverage(
        decoupling=decoupling_report,
        protection_path=protection_report,
        track_width=track_report,
        reference_plane=plane_report,
        thermal_via=thermal_report,
    )


def _findings(coverage: _MeasurementCoverage) -> tuple[DesignLintFinding, ...]:
    candidates = pcb_measurement_coverage_candidates(
        pcb_decoupling_coverage=coverage.decoupling,
        pcb_protection_path_coverage=coverage.protection_path,
        pcb_track_width_coverage=coverage.track_width,
        pcb_reference_plane_coverage=coverage.reference_plane,
        pcb_thermal_via_coverage=coverage.thermal_via,
    )
    return tuple(
        DesignLintFinding(
            rule_id=candidate.rule_id,
            fingerprint=candidate_fingerprint(candidate),
            subject=candidate.subject,
            message=candidate.message,
            evidence=candidate.evidence,
            mode="review",
            disposition="OPEN",
        )
        for candidate in candidates
    )


def _validate(
    coverage: _MeasurementCoverage,
    findings: tuple[DesignLintFinding, ...],
    *,
    schema_version: ReportSchemaVersion = "55",
    complete: bool = True,
) -> None:
    validate_pcb_measurement_findings(
        findings=findings,
        complete=complete,
        schema_version=schema_version,
        pcb_decoupling=coverage.decoupling,
        pcb_protection_path=coverage.protection_path,
        pcb_track_width=coverage.track_width,
        pcb_reference_plane=coverage.reference_plane,
        pcb_thermal_via=coverage.thermal_via,
    )


def _alter_finding(
    finding: DesignLintFinding,
    change: Callable[[dict[str, object]], None],
) -> DesignLintFinding:
    fields = finding.model_dump()
    change(fields)
    return DesignLintFinding.model_validate(fields)


def test_schema_55_replays_all_five_measurement_candidate_families() -> None:
    coverage = _coverage()
    findings = _findings(coverage)

    assert {finding.rule_id for finding in findings} == _RULE_IDS
    _validate(coverage, findings)


@pytest.mark.parametrize("rule_id", sorted(_RULE_IDS))
@pytest.mark.parametrize("field", ["subject", "message", "evidence", "fingerprint"])
def test_schema_55_rejects_changed_candidate_projection(rule_id: str, field: str) -> None:
    coverage = _coverage()
    findings = _findings(coverage)
    target = next(item for item in findings if item.rule_id == rule_id)

    def change(fields: dict[str, object]) -> None:
        if field in {"subject", "message"}:
            fields[field] = "altered report field"
        elif field == "fingerprint":
            fields[field] = "a" * 64
        else:
            evidence = cast(dict[str, object], fields["evidence"])
            evidence[next(iter(evidence))] = ("altered evidence",)
            fields["evidence"] = evidence

    changed = tuple(_alter_finding(item, change) if item is target else item for item in findings)
    with pytest.raises(ValueError, match="PCB measurement findings"):
        _validate(coverage, changed)


def test_schema_55_rejects_missing_measurement_candidate() -> None:
    coverage = _coverage()
    findings = _findings(coverage)

    with pytest.raises(ValueError, match="PCB measurement findings"):
        _validate(coverage, findings[1:])


def test_schema_54_compatibility_and_incomplete_findings_keep_prior_behavior() -> None:
    coverage = _coverage()
    findings = _findings(coverage)
    changed = _alter_finding(findings[0], lambda fields: fields.update(subject="legacy subject"))
    legacy_findings = (changed, *findings[1:])

    _validate(coverage, legacy_findings, schema_version="54")
    _validate(coverage, legacy_findings, complete=False)


def test_schema_55_empty_coverage_replays_no_findings() -> None:
    coverage = _MeasurementCoverage(
        decoupling=PcbDecouplingCoverageReport(),
        protection_path=PcbProtectionPathCoverageReport(),
        track_width=PcbTrackWidthCoverageReport(),
        reference_plane=PcbReferencePlaneCoverageReport(),
        thermal_via=PcbThermalViaCoverageReport(),
    )

    _validate(coverage, ())
