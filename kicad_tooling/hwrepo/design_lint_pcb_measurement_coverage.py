"""Coverage adapters for measured PCB placement, width, plane, and route checks."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel

from .design_lint_pcb_coverage_common import (
    CoverageEntry,
    PcbGeometrySourceEvidence,
    PcbRuleMode,
    geometry_coverage_report,
)
from .model_primitives import Digest
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_decoupling import pcb_decoupling_entries
from .pcb_decoupling_models import PcbDecouplingCoverageReport, PcbDecouplingMap
from .pcb_protection_path import pcb_protection_path_entries
from .pcb_protection_path_models import (
    PcbProtectionPathCoverageReport,
    PcbProtectionPathMap,
)
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport, PcbReferencePlaneMap
from .pcb_reference_planes import pcb_reference_plane_entries
from .pcb_switching_loop_models import (
    PcbSwitchingLoopCoverageReport,
    PcbSwitchingLoopMap,
)
from .pcb_switching_loop_review import pcb_switching_loop_entries
from .pcb_thermal_via_models import PcbThermalViaCoverageReport, PcbThermalViaMap
from .pcb_thermal_vias import pcb_thermal_via_entries
from .pcb_track_width import pcb_track_width_entries
from .pcb_track_width_models import PcbTrackWidthCoverageReport, PcbTrackWidthMap

MapT = TypeVar("MapT", bound=BaseModel)
ReportT = TypeVar("ReportT", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class PcbMeasurementCoverageModes:
    """Policy modes admitted by the measured PCB coverage service."""

    decoupling: PcbRuleMode
    protection_path: PcbRuleMode
    track_width: PcbRuleMode
    reference_plane: PcbRuleMode
    switching_loop: PcbRuleMode
    thermal_via: PcbRuleMode


@dataclass(frozen=True, slots=True)
class PcbMeasurementCoverageReports:
    """Measured coverage reports keyed by their electrical or layout theme."""

    decoupling: PcbDecouplingCoverageReport
    protection_path: PcbProtectionPathCoverageReport
    track_width: PcbTrackWidthCoverageReport
    reference_plane: PcbReferencePlaneCoverageReport
    switching_loop: PcbSwitchingLoopCoverageReport
    thermal_via: PcbThermalViaCoverageReport


def _coverage(
    report_type: type[ReportT],
    requirements: MapT | None,
    mode: PcbRuleMode,
    entry_scanner: Callable[[MapT, PcbConnectivitySnapshot], tuple[CoverageEntry, ...]],
    evidence: PcbGeometrySourceEvidence,
    netlist_sha256: Digest,
) -> ReportT:
    if requirements is None:
        return report_type()
    if mode == "off":
        return report_type(status="DISABLED", mode=mode)
    entries = entry_scanner(requirements, evidence.snapshot)
    return geometry_coverage_report(
        report_type, requirements, mode, entries, evidence, netlist_sha256
    )


def measurement_coverage_reports(
    *,
    decoupling_map: PcbDecouplingMap | None,
    protection_path_map: PcbProtectionPathMap | None,
    track_width_map: PcbTrackWidthMap | None,
    reference_plane_map: PcbReferencePlaneMap | None,
    switching_loop_map: PcbSwitchingLoopMap | None,
    thermal_via_map: PcbThermalViaMap | None,
    rule_modes: PcbMeasurementCoverageModes,
    evidence: PcbGeometrySourceEvidence,
    netlist_sha256: Digest,
) -> PcbMeasurementCoverageReports:
    """Build coverage for the measured PCB geometry requirement maps."""
    return PcbMeasurementCoverageReports(
        decoupling=_coverage(
            PcbDecouplingCoverageReport,
            decoupling_map,
            rule_modes.decoupling,
            pcb_decoupling_entries,
            evidence,
            netlist_sha256,
        ),
        protection_path=_coverage(
            PcbProtectionPathCoverageReport,
            protection_path_map,
            rule_modes.protection_path,
            pcb_protection_path_entries,
            evidence,
            netlist_sha256,
        ),
        track_width=_coverage(
            PcbTrackWidthCoverageReport,
            track_width_map,
            rule_modes.track_width,
            pcb_track_width_entries,
            evidence,
            netlist_sha256,
        ),
        reference_plane=_coverage(
            PcbReferencePlaneCoverageReport,
            reference_plane_map,
            rule_modes.reference_plane,
            pcb_reference_plane_entries,
            evidence,
            netlist_sha256,
        ),
        switching_loop=_coverage(
            PcbSwitchingLoopCoverageReport,
            switching_loop_map,
            rule_modes.switching_loop,
            pcb_switching_loop_entries,
            evidence,
            netlist_sha256,
        ),
        thermal_via=_coverage(
            PcbThermalViaCoverageReport,
            thermal_via_map,
            rule_modes.thermal_via,
            pcb_thermal_via_entries,
            evidence,
            netlist_sha256,
        ),
    )
