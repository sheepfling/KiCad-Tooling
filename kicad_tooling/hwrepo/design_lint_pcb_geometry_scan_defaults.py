"""Construct explicit reports when a PCB geometry scan is unused or disabled."""

from __future__ import annotations

from typing import Literal

from .design_lint_pcb_geometry_scan_models import PcbGeometryScanReports
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_models import PcbSignalPathRuleCoverageReport
from .pcb_keepout_models import PcbKeepoutCoverageReport
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .pcb_thermal_via_records import (
    PcbThermalViaCoverageReport,
)
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport
from .project_models import ProjectKind

Mode = Literal["review", "block", "off"]


def unconfigured_pcb_geometry_reports(
    *, project_kind: ProjectKind, inventory_mode: Mode
) -> PcbGeometryScanReports:
    """Return neutral reports without invoking native capture or guessing coverage."""
    return PcbGeometryScanReports(
        decoupling=PcbDecouplingCoverageReport(),
        protection_path=PcbProtectionPathCoverageReport(),
        track_width=PcbTrackWidthCoverageReport(),
        reference_plane=PcbReferencePlaneCoverageReport(),
        switching_loop=PcbSwitchingLoopCoverageReport(),
        signal_path=PcbSignalPathRuleCoverageReport(),
        keepout=PcbKeepoutCoverageReport(),
        rf_module_antenna=PcbRfModuleAntennaCoverageReport(),
        touch_pad_clearance=PcbTouchPadClearanceCoverageReport(),
        thermal_via=PcbThermalViaCoverageReport(),
        geometry_candidates=(),
        component_inventory=PcbComponentInventoryCoverageReport(
            status="DISABLED" if project_kind is ProjectKind.PCB else "NOT_APPLICABLE",
            mode=inventory_mode if project_kind is ProjectKind.PCB else None,
        ),
    )


def disabled_pcb_geometry_reports(
    *,
    project_kind: ProjectKind,
    inventory_mode: Mode,
    decoupling: tuple[bool, Mode],
    protection_path: tuple[bool, Mode],
    track_width: tuple[bool, Mode],
    reference_plane: tuple[bool, Mode],
    switching_loop: tuple[bool, Mode],
    signal_path: tuple[bool, Mode],
    keepout: tuple[bool, Mode],
    rf_antenna: tuple[bool, Mode],
    touch_pad_clearance: tuple[bool, Mode],
    thermal_via: tuple[bool, Mode],
) -> PcbGeometryScanReports:
    """Preserve per-project OFF decisions without running the native PCB probe."""
    decoupling_configured, decoupling_mode = decoupling
    protection_path_configured, protection_path_mode = protection_path
    track_width_configured, track_width_mode = track_width
    reference_plane_configured, reference_plane_mode = reference_plane
    switching_loop_configured, switching_loop_mode = switching_loop
    signal_path_configured, signal_path_mode = signal_path
    keepout_configured, keepout_mode = keepout
    rf_antenna_configured, rf_antenna_mode = rf_antenna
    touch_pad_configured, touch_pad_mode = touch_pad_clearance
    thermal_via_configured, thermal_via_mode = thermal_via
    return PcbGeometryScanReports(
        decoupling=(
            PcbDecouplingCoverageReport(status="DISABLED", mode=decoupling_mode)
            if decoupling_configured
            else PcbDecouplingCoverageReport()
        ),
        protection_path=(
            PcbProtectionPathCoverageReport(status="DISABLED", mode=protection_path_mode)
            if protection_path_configured
            else PcbProtectionPathCoverageReport()
        ),
        track_width=(
            PcbTrackWidthCoverageReport(status="DISABLED", mode=track_width_mode)
            if track_width_configured
            else PcbTrackWidthCoverageReport()
        ),
        reference_plane=(
            PcbReferencePlaneCoverageReport(status="DISABLED", mode=reference_plane_mode)
            if reference_plane_configured
            else PcbReferencePlaneCoverageReport()
        ),
        switching_loop=(
            PcbSwitchingLoopCoverageReport(status="DISABLED", mode=switching_loop_mode)
            if switching_loop_configured
            else PcbSwitchingLoopCoverageReport()
        ),
        signal_path=(
            PcbSignalPathRuleCoverageReport(status="DISABLED", mode=signal_path_mode)
            if signal_path_configured
            else PcbSignalPathRuleCoverageReport()
        ),
        keepout=(
            PcbKeepoutCoverageReport(status="DISABLED", mode=keepout_mode)
            if keepout_configured
            else PcbKeepoutCoverageReport()
        ),
        rf_module_antenna=(
            PcbRfModuleAntennaCoverageReport(status="DISABLED", mode=rf_antenna_mode)
            if rf_antenna_configured
            else PcbRfModuleAntennaCoverageReport()
        ),
        touch_pad_clearance=(
            PcbTouchPadClearanceCoverageReport(status="DISABLED", mode=touch_pad_mode)
            if touch_pad_configured
            else PcbTouchPadClearanceCoverageReport()
        ),
        thermal_via=(
            PcbThermalViaCoverageReport(status="DISABLED", mode=thermal_via_mode)
            if thermal_via_configured
            else PcbThermalViaCoverageReport()
        ),
        geometry_candidates=(),
        component_inventory=PcbComponentInventoryCoverageReport(
            status="DISABLED" if project_kind is ProjectKind.PCB else "NOT_APPLICABLE",
            mode=inventory_mode if project_kind is ProjectKind.PCB else None,
        ),
    )
