"""Coverage adapters for PCB path rules, keepout intent, and RF antenna maps."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .contract_coach_models import ContractCoachReport
from .design_lint_pcb_coverage_common import (
    PcbGeometrySourceEvidence,
    PcbRuleMode,
    geometry_coverage_report,
    map_sha256,
)
from .model_primitives import Digest
from .pcb_drc_models import (
    PcbSignalPathRuleCoverageReport,
    PcbSignalPathRuleMap,
)
from .pcb_drc_source_scan import scan_source_bound_signal_path_map
from .pcb_keepout_models import (
    PcbKeepoutCoverageReport,
    PcbKeepoutMap,
)
from .pcb_keepouts import pcb_keepout_entries
from .pcb_rf_antenna import pcb_rf_module_antenna_entries
from .pcb_rf_antenna_models import (
    PcbRfModuleAntennaCoverageReport,
    PcbRfModuleAntennaMap,
)
from .pcb_touch_pad_clearance import touch_pad_clearance_entries
from .pcb_touch_pad_clearance_models import (
    PcbTouchPadClearanceCoverageReport,
    PcbTouchPadClearanceMap,
)
from .project_configuration_sources import ProjectConfigurationSources


@dataclass(frozen=True, slots=True)
class PcbLayoutCoverageModes:
    """Policy modes admitted by the path, keepout, and RF coverage service."""

    signal_path: PcbRuleMode
    keepout: PcbRuleMode
    rf_antenna: PcbRuleMode
    touch_pad_clearance: PcbRuleMode


@dataclass(frozen=True, slots=True)
class PcbLayoutCoverageReports:
    """Layout coverage reports keyed by their review theme."""

    signal_path: PcbSignalPathRuleCoverageReport
    keepout: PcbKeepoutCoverageReport
    rf_antenna: PcbRfModuleAntennaCoverageReport
    touch_pad_clearance: PcbTouchPadClearanceCoverageReport


def layout_coverage_reports(
    *,
    root: Path,
    project_configuration_sources: ProjectConfigurationSources | None,
    coach: ContractCoachReport,
    native_summary: Path,
    signal_path_map: PcbSignalPathRuleMap | None,
    keepout_map: PcbKeepoutMap | None,
    rf_antenna_map: PcbRfModuleAntennaMap | None,
    touch_pad_clearance_map: PcbTouchPadClearanceMap | None,
    rule_modes: PcbLayoutCoverageModes,
    evidence: PcbGeometrySourceEvidence,
) -> PcbLayoutCoverageReports:
    """Build layout and RF coverage from the already verified native snapshot."""
    if coach.netlist_sha256 is None:
        raise ValueError("Source-bound native netlist hash is unavailable for PCB coverage")
    netlist_sha256: Digest = coach.netlist_sha256
    signal_path_mode = rule_modes.signal_path
    signal_path_report = PcbSignalPathRuleCoverageReport()
    if signal_path_map is not None:
        if signal_path_mode == "off":
            signal_path_report = PcbSignalPathRuleCoverageReport(
                status="DISABLED", mode=signal_path_mode, map_sha256=map_sha256(signal_path_map)
            )
        else:
            if coach.observed is None:
                raise ValueError("Source-bound native netlist is unavailable for mapped paths")
            if project_configuration_sources is None:
                raise ValueError("Source-bound PCB DRC requires captured project configuration")
            pcb_command_path = evidence.command_path
            signal_path_report = scan_source_bound_signal_path_map(
                root,
                project_configuration_sources,
                signal_path_map,
                coach.observed,
                dict(coach.source_hashes),
                native_summary,
                evidence.snapshot,
                evidence.snapshot_path,
                evidence.snapshot_sha256,
                evidence.command,
                pcb_command_path,
                evidence.command_sha256,
                signal_path_mode,
            )

    keepout_mode = rule_modes.keepout
    keepout_report = PcbKeepoutCoverageReport()
    if keepout_map is not None:
        if keepout_mode == "off":
            keepout_report = PcbKeepoutCoverageReport(
                status="DISABLED", mode=keepout_mode, map_sha256=map_sha256(keepout_map)
            )
        else:
            entries = pcb_keepout_entries(keepout_map, evidence.snapshot)
            keepout_report = geometry_coverage_report(
                PcbKeepoutCoverageReport,
                keepout_map,
                keepout_mode,
                entries,
                evidence,
                netlist_sha256,
            )

    rf_mode = rule_modes.rf_antenna
    rf_antenna_report = PcbRfModuleAntennaCoverageReport()
    if rf_antenna_map is not None:
        if rf_mode == "off":
            rf_antenna_report = PcbRfModuleAntennaCoverageReport(
                status="DISABLED", mode=rf_mode, map_sha256=map_sha256(rf_antenna_map)
            )
        else:
            if coach.observed is None:
                raise ValueError("Source-bound native netlist is unavailable for mapped RF modules")
            entries = pcb_rf_module_antenna_entries(
                rf_antenna_map, coach.observed, evidence.snapshot
            )
            rf_antenna_report = geometry_coverage_report(
                PcbRfModuleAntennaCoverageReport,
                rf_antenna_map,
                rf_mode,
                entries,
                evidence,
                netlist_sha256,
            )

    touch_pad_clearance_mode = rule_modes.touch_pad_clearance
    touch_pad_clearance_report = PcbTouchPadClearanceCoverageReport()
    if touch_pad_clearance_map is not None:
        authored_sha256 = map_sha256(touch_pad_clearance_map)
        if touch_pad_clearance_mode == "off":
            touch_pad_clearance_report = PcbTouchPadClearanceCoverageReport(
                status="DISABLED",
                mode=touch_pad_clearance_mode,
                map_sha256=authored_sha256,
            )
        else:
            request_sha256 = evidence.snapshot.touch_pad_clearance_requests_sha256
            if request_sha256 is None:
                raise ValueError("Native touch-pad measurement request digest is unavailable")
            if coach.observed is None:
                raise ValueError(
                    "Source-bound native netlist is unavailable for touch-pad clearance"
                )
            entries = touch_pad_clearance_entries(
                touch_pad_clearance_map,
                evidence.snapshot,
                coach.observed,
            )
            touch_pad_clearance_report = PcbTouchPadClearanceCoverageReport(
                status=(
                    "COMPLETE"
                    if all(item.status == "COMPLETE" for item in entries)
                    else "INCOMPLETE"
                ),
                mode=touch_pad_clearance_mode,
                map_sha256=authored_sha256,
                board_path=evidence.board_path,
                board_sha256=evidence.board_sha256,
                snapshot_path=evidence.snapshot_relative_path,
                snapshot_sha256=evidence.snapshot_sha256,
                probe_sha256=evidence.probe_sha256,
                request_sha256=request_sha256,
                kicad_version=evidence.snapshot.kicad_version,
                image=evidence.snapshot.image,
                netlist_sha256=netlist_sha256,
                requirement_count=len(entries),
                entries=entries,
            )
    return PcbLayoutCoverageReports(
        signal_path=signal_path_report,
        keepout=keepout_report,
        rf_antenna=rf_antenna_report,
        touch_pad_clearance=touch_pad_clearance_report,
    )
