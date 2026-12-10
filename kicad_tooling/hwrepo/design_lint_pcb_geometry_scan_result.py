"""Named output contract for source-bound PCB geometry scans."""

from __future__ import annotations

from dataclasses import dataclass

from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_models import PcbSignalPathRuleCoverageReport
from .pcb_keepout_models import PcbKeepoutCoverageReport
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .pcb_thermal_via_models import PcbThermalViaCoverageReport
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport


@dataclass(frozen=True, slots=True)
class PcbGeometryCoverageReports:
    """Coverage from each PCB geometry review theme, addressed by name."""

    decoupling: PcbDecouplingCoverageReport
    protection_path: PcbProtectionPathCoverageReport
    track_width: PcbTrackWidthCoverageReport
    reference_plane: PcbReferencePlaneCoverageReport
    switching_loop: PcbSwitchingLoopCoverageReport
    signal_path: PcbSignalPathRuleCoverageReport
    keepout: PcbKeepoutCoverageReport
    rf_antenna: PcbRfModuleAntennaCoverageReport
    touch_pad_clearance: PcbTouchPadClearanceCoverageReport
    component_inventory: PcbComponentInventoryCoverageReport
    thermal_via: PcbThermalViaCoverageReport
