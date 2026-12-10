"""Replay saved exposed-pad scope findings from their typed project sources."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_pcb_thermal_pad_scope import (
    explicit_thermal_pad_scope_candidates,
)
from kicad_tooling.hwrepo.design_lint_pcb_thermal_pad_scope_report_sources import (
    capture_thermal_pad_scope_report_source_scan,
    thermal_pad_scope_candidates_from_report_source,
)
from kicad_tooling.hwrepo.design_lint_report_pcb_thermal_pad_scope_validation import (
    validate_pcb_thermal_pad_scope_report_sources,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.netlist_candidate_report_source_models import (
    NetlistCandidateReportSourceScan,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pcb_thermal_pad_scope_report_source_models import (
    PcbThermalPadScopeReportSourceScan,
)
from kicad_tooling.hwrepo.pcb_thermal_via_models import (
    PcbThermalViaCoverageReport,
    pcb_thermal_via_map_sha256,
)
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.pcb_thermal_vias_support import mapping, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_NETLIST_SHA256 = "a" * 64
_MANIFEST_SHA256 = "b" * 64


def _observed() -> NetlistContract:
    return NetlistContract(
        components={
            "U1": ComponentContract(value="Controller", footprint="Synthetic:QFN"),
            "U2": ComponentContract(value="Regulator", footprint="Synthetic:DFN"),
        },
        nets={},
        pin_functions={"U1.9": "EP", "U2.5": "Exposed Pad"},
    )


def _finding(candidate: Candidate) -> DesignLintFinding:
    return DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint=candidate_fingerprint(candidate),
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence,
        mode="review",
        disposition="OPEN",
    )


def _route(
    *,
    project_kind: ProjectKind = ProjectKind.PCB,
) -> tuple[NetlistCandidateReportSourceScan, PcbThermalPadScopeReportSourceScan]:
    observed = _observed()
    thermal_map = mapping(requirement(pad="U1.9"))
    netlist_source = NetlistCandidateReportSourceScan(
        netlist_sha256=_NETLIST_SHA256,
        observed_netlist=observed,
    )
    candidates = (
        explicit_thermal_pad_scope_candidates(observed, thermal_map)
        if project_kind in {ProjectKind.PCB, ProjectKind.PCB_ONLY}
        else ()
    )
    source_scan = capture_thermal_pad_scope_report_source_scan(
        candidates,
        netlist_source,
        project_kind=project_kind,
        project_manifest_sha256=_MANIFEST_SHA256,
        thermal_via_map=thermal_map,
    )
    assert source_scan is not None
    return netlist_source, source_scan


def _validate(
    findings: tuple[DesignLintFinding, ...],
    netlist_source: NetlistCandidateReportSourceScan,
    source_scan: PcbThermalPadScopeReportSourceScan,
    *,
    coverage: PcbThermalViaCoverageReport | None = None,
    project_manifest_sha256: str | None = _MANIFEST_SHA256,
) -> None:
    thermal_via_coverage = coverage or PcbThermalViaCoverageReport(
        status="DISABLED",
        mode="off",
        map_sha256=source_scan.thermal_via_map_sha256,
    )
    validate_pcb_thermal_pad_scope_report_sources(
        findings=findings,
        source_scan=source_scan,
        netlist_source_scan=netlist_source,
        thermal_via_coverage=thermal_via_coverage,
        report_netlist_sha256=_NETLIST_SHA256,
        report_project_manifest_sha256=project_manifest_sha256,
        schema_version="66",
        findings_complete=True,
    )


def test_complete_report_replays_exact_map_suppression_and_prompt_projection() -> None:
    netlist_source, source_scan = _route()
    candidates = thermal_pad_scope_candidates_from_report_source(netlist_source, source_scan)

    assert tuple(item.evidence["pin"] for item in candidates) == (("U2.5",),)
    _validate(tuple(_finding(item) for item in candidates), netlist_source, source_scan)


def test_complete_report_rejects_missing_or_tampered_prompt_projection() -> None:
    netlist_source, source_scan = _route()

    with pytest.raises(ValueError, match="findings must match retained project"):
        _validate((), netlist_source, source_scan)


def test_project_kind_and_manifest_identity_are_part_of_the_replayed_context() -> None:
    netlist_source, schematic_scan = _route(project_kind=ProjectKind.SCHEMATIC)
    assert thermal_pad_scope_candidates_from_report_source(netlist_source, schematic_scan) == ()
    _validate((), netlist_source, schematic_scan)

    pcb_source, pcb_scan = _route()
    pcb_candidates = thermal_pad_scope_candidates_from_report_source(pcb_source, pcb_scan)
    with pytest.raises(ValueError, match="project kind must match report manifest"):
        _validate(
            tuple(_finding(item) for item in pcb_candidates),
            pcb_source,
            pcb_scan,
            project_manifest_sha256="c" * 64,
        )


def test_source_map_digest_must_match_coverage_and_retained_policy() -> None:
    netlist_source, source_scan = _route()
    candidates = thermal_pad_scope_candidates_from_report_source(netlist_source, source_scan)
    findings = tuple(_finding(item) for item in candidates)
    bad_coverage = PcbThermalViaCoverageReport(
        status="DISABLED",
        mode="off",
        map_sha256="c" * 64,
    )
    with pytest.raises(ValueError, match="source map must match thermal-via coverage"):
        _validate(findings, netlist_source, source_scan, coverage=bad_coverage)

    assert source_scan.thermal_via_map is not None
    with pytest.raises(ValueError, match="digest must match the retained map"):
        PcbThermalPadScopeReportSourceScan.model_validate(
            {
                **source_scan.model_dump(mode="python"),
                "thermal_via_map_sha256": "c" * 64,
            }
        )


def test_schema_66_requires_a_source_scan_for_complete_native_netlists() -> None:
    netlist_source, _source_scan = _route()
    with pytest.raises(ValueError, match="schema v66 requires thermal-pad scope source rows"):
        validate_pcb_thermal_pad_scope_report_sources(
            findings=(),
            source_scan=None,
            netlist_source_scan=netlist_source,
            thermal_via_coverage=PcbThermalViaCoverageReport(),
            report_netlist_sha256=_NETLIST_SHA256,
            report_project_manifest_sha256=_MANIFEST_SHA256,
            schema_version="66",
            findings_complete=True,
        )


def test_thermal_map_digest_is_the_coverage_identity() -> None:
    _netlist_source, source_scan = _route()

    assert source_scan.thermal_via_map_sha256 == pcb_thermal_via_map_sha256(
        source_scan.thermal_via_map
    )
