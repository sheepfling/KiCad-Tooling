"""Typed output groups for one source-bound PCB geometry scan."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_types import Candidate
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


@dataclass(frozen=True, slots=True)
class PcbGeometryScanReports:
    """Named coverage reports and findings from one native PCB snapshot."""

    decoupling: PcbDecouplingCoverageReport
    protection_path: PcbProtectionPathCoverageReport
    track_width: PcbTrackWidthCoverageReport
    reference_plane: PcbReferencePlaneCoverageReport
    switching_loop: PcbSwitchingLoopCoverageReport
    signal_path: PcbSignalPathRuleCoverageReport
    keepout: PcbKeepoutCoverageReport
    rf_module_antenna: PcbRfModuleAntennaCoverageReport
    touch_pad_clearance: PcbTouchPadClearanceCoverageReport
    thermal_via: PcbThermalViaCoverageReport
    geometry_candidates: tuple[Candidate, ...]
    component_inventory: PcbComponentInventoryCoverageReport
