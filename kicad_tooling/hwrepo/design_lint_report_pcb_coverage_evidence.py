"""Typed PCB coverage groups passed into saved-report validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .pcb_thermal_via_models import PcbThermalViaCoverageReport
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport


@dataclass(frozen=True, slots=True)
class PcbCoverageEvidence:
    """Source-bound PCB inventory, measurement, and clearance reports."""

    component_inventory: PcbComponentInventoryCoverageReport
    rf_module_antenna: PcbRfModuleAntennaCoverageReport
    touch_pad_clearance: PcbTouchPadClearanceCoverageReport
    decoupling: PcbDecouplingCoverageReport = field(default_factory=PcbDecouplingCoverageReport)
    protection_path: PcbProtectionPathCoverageReport = field(
        default_factory=PcbProtectionPathCoverageReport
    )
    track_width: PcbTrackWidthCoverageReport = field(default_factory=PcbTrackWidthCoverageReport)
    reference_plane: PcbReferencePlaneCoverageReport = field(
        default_factory=PcbReferencePlaneCoverageReport
    )
    switching_loop: PcbSwitchingLoopCoverageReport = field(
        default_factory=PcbSwitchingLoopCoverageReport
    )
    thermal_via: PcbThermalViaCoverageReport = field(default_factory=PcbThermalViaCoverageReport)


class PcbCoverageReportSource(Protocol):
    """Report fields needed to construct one typed PCB evidence group."""

    pcb_component_inventory: PcbComponentInventoryCoverageReport
    pcb_rf_module_antenna_coverage: PcbRfModuleAntennaCoverageReport
    pcb_touch_pad_clearance_coverage: PcbTouchPadClearanceCoverageReport
    pcb_decoupling: PcbDecouplingCoverageReport
    pcb_protection_path: PcbProtectionPathCoverageReport
    pcb_track_width: PcbTrackWidthCoverageReport
    pcb_reference_plane: PcbReferencePlaneCoverageReport
    pcb_switching_loop: PcbSwitchingLoopCoverageReport
    pcb_thermal_via_coverage: PcbThermalViaCoverageReport


def pcb_coverage_evidence_from_report(report: PcbCoverageReportSource) -> PcbCoverageEvidence:
    """Project report-owned PCB fields into the typed validation group."""
    return PcbCoverageEvidence(
        component_inventory=report.pcb_component_inventory,
        rf_module_antenna=report.pcb_rf_module_antenna_coverage,
        touch_pad_clearance=report.pcb_touch_pad_clearance_coverage,
        decoupling=report.pcb_decoupling,
        protection_path=report.pcb_protection_path,
        track_width=report.pcb_track_width,
        reference_plane=report.pcb_reference_plane,
        switching_loop=report.pcb_switching_loop,
        thermal_via=report.pcb_thermal_via_coverage,
    )
