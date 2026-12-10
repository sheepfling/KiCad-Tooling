"""Replay saved PCB measurement findings from retained typed coverage."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_pcb_measurement_candidates import pcb_measurement_coverage_candidates
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_thermal_via_models import PcbThermalViaCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport

_RULE_IDS = frozenset(
    {
        "pcb.decoupling_proximity",
        "pcb.protection_entry_path",
        "pcb.minimum_track_width",
        "pcb.reference_plane_coverage",
        "pcb.thermal_via_coverage",
    }
)
_FINDING_MISMATCH = "PCB measurement findings must match retained coverage entries"


def validate_pcb_measurement_findings(
    *,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    schema_version: ReportSchemaVersion,
    pcb_decoupling: PcbDecouplingCoverageReport,
    pcb_protection_path: PcbProtectionPathCoverageReport,
    pcb_track_width: PcbTrackWidthCoverageReport,
    pcb_reference_plane: PcbReferencePlaneCoverageReport,
    pcb_thermal_via: PcbThermalViaCoverageReport,
) -> None:
    """Require schema-55 reports to preserve the live measurement projection."""
    if not complete or not report_schema_is_at_least(schema_version, 55):
        return
    candidates = pcb_measurement_coverage_candidates(
        pcb_decoupling_coverage=pcb_decoupling,
        pcb_protection_path_coverage=pcb_protection_path,
        pcb_track_width_coverage=pcb_track_width,
        pcb_reference_plane_coverage=pcb_reference_plane,
        pcb_thermal_via_coverage=pcb_thermal_via,
    )
    validate_report_candidate_projection(
        findings,
        candidates,
        _RULE_IDS,
        _FINDING_MISMATCH,
    )
