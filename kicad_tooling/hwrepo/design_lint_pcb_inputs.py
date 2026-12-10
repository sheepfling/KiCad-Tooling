"""Typed source-bound coverage inputs for PCB candidate translation."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_types import Candidate
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_models import PcbDifferentialPairRuleCoverageReport, PcbSignalPathRuleCoverageReport
from .pcb_keepout_models import PcbKeepoutCoverageReport
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .pcb_thermal_via_models import PcbThermalViaCoverageReport, PcbThermalViaMap
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport


@dataclass(frozen=True, slots=True)
class PcbThermalViaCandidateInputs:
    """Keep the authored thermal-via map beside its resolved coverage report."""

    coverage: PcbThermalViaCoverageReport | None
    authored_map: PcbThermalViaMap | None


@dataclass(frozen=True, slots=True)
class PcbMeasurementCandidateInputs:
    """Resolved PCB measurement coverage consumed by measurement translators."""

    decoupling: PcbDecouplingCoverageReport | None
    protection_path: PcbProtectionPathCoverageReport | None
    track_width: PcbTrackWidthCoverageReport | None
    reference_plane: PcbReferencePlaneCoverageReport | None
    thermal_via: PcbThermalViaCandidateInputs


@dataclass(frozen=True, slots=True)
class PcbRequirementCandidateInputs:
    """Authored PCB requirement coverage consumed by requirement translators."""

    switching_loop: PcbSwitchingLoopCoverageReport | None
    differential_pair: PcbDifferentialPairRuleCoverageReport | None
    signal_path: PcbSignalPathRuleCoverageReport | None
    keepout: PcbKeepoutCoverageReport | None
    rf_antenna: PcbRfModuleAntennaCoverageReport | None
    touch_pad_clearance: PcbTouchPadClearanceCoverageReport | None


@dataclass(frozen=True, slots=True)
class PcbCandidateInputs:
    """Coordinate PCB candidate sources while keeping translator inputs narrow."""

    component_inventory: PcbComponentInventoryCoverageReport | None
    measurements: PcbMeasurementCandidateInputs
    requirements: PcbRequirementCandidateInputs
    is_pcb_project: bool = False
    dru_rule_candidates: tuple[Candidate, ...] = ()
    native_drc_candidates: tuple[Candidate, ...] = ()
