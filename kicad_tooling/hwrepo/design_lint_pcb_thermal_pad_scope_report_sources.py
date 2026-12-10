"""Capture and replay the project-scoped thermal-pad review candidate source."""

from __future__ import annotations

from .design_lint_finding_identity import candidate_fingerprint
from .design_lint_pcb_thermal_pad_scope import explicit_thermal_pad_scope_candidates
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan
from .pcb_thermal_pad_scope_report_source_models import PcbThermalPadScopeReportSourceScan
from .pcb_thermal_via_models import PcbThermalViaMap, pcb_thermal_via_map_sha256
from .project_models import ProjectKind

THERMAL_PAD_SCOPE_RULE_ID = "pcb.explicit_thermal_pad_scope_unreviewed"
_PCB_PROJECT_KINDS = frozenset({ProjectKind.PCB, ProjectKind.PCB_ONLY})


def thermal_pad_scope_candidates_from_report_source(
    netlist_source: NetlistCandidateReportSourceScan,
    source_scan: PcbThermalPadScopeReportSourceScan,
) -> tuple[Candidate, ...]:
    """Replay prompts from the shared native netlist and retained project context."""
    if source_scan.project_kind not in _PCB_PROJECT_KINDS:
        return ()
    return explicit_thermal_pad_scope_candidates(
        netlist_source.observed_netlist,
        source_scan.thermal_via_map,
    )


def capture_thermal_pad_scope_report_source_scan(
    candidates: tuple[Candidate, ...],
    netlist_source: NetlistCandidateReportSourceScan | None,
    *,
    project_kind: ProjectKind | None,
    project_manifest_sha256: Digest | None,
    thermal_via_map: PcbThermalViaMap | None,
) -> PcbThermalPadScopeReportSourceScan | None:
    """Retain map and project scope, requiring them to reproduce live candidates."""
    if netlist_source is None:
        return None
    source_scan = PcbThermalPadScopeReportSourceScan(
        project_kind=project_kind,
        project_manifest_sha256=project_manifest_sha256,
        thermal_via_map=thermal_via_map,
        thermal_via_map_sha256=pcb_thermal_via_map_sha256(thermal_via_map),
    )
    expected = thermal_pad_scope_candidates_from_report_source(netlist_source, source_scan)
    actual = tuple(
        candidate for candidate in candidates if candidate.rule_id == THERMAL_PAD_SCOPE_RULE_ID
    )
    if tuple(map(candidate_fingerprint, actual)) != tuple(map(candidate_fingerprint, expected)):
        raise ValueError("Thermal-pad scope source rows must match the live candidate owner")
    return source_scan
