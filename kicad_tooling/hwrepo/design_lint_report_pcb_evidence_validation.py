"""Cross-check PCB evidence sources embedded in one design-lint report."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TypeAlias

from .model_primitives import Digest, RepositoryPath
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_models import PcbDifferentialPairRuleCoverageReport, PcbSignalPathRuleCoverageReport
from .pcb_drc_source_evidence import drc_coverage_matches_sources
from .pcb_keepout_models import PcbKeepoutCoverageReport
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .pcb_thermal_via_models import PcbThermalViaCoverageReport
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport
from .source_state_models import PathDigestInventory

PcbSourceCoverage: TypeAlias = (
    PcbComponentInventoryCoverageReport
    | PcbDecouplingCoverageReport
    | PcbDifferentialPairRuleCoverageReport
    | PcbKeepoutCoverageReport
    | PcbProtectionPathCoverageReport
    | PcbReferencePlaneCoverageReport
    | PcbRfModuleAntennaCoverageReport
    | PcbSignalPathRuleCoverageReport
    | PcbSwitchingLoopCoverageReport
    | PcbTouchPadClearanceCoverageReport
    | PcbThermalViaCoverageReport
    | PcbTrackWidthCoverageReport
)

PcbNetlistSourceCoverage: TypeAlias = (
    PcbComponentInventoryCoverageReport
    | PcbDecouplingCoverageReport
    | PcbKeepoutCoverageReport
    | PcbProtectionPathCoverageReport
    | PcbReferencePlaneCoverageReport
    | PcbRfModuleAntennaCoverageReport
    | PcbSwitchingLoopCoverageReport
    | PcbTouchPadClearanceCoverageReport
    | PcbThermalViaCoverageReport
    | PcbTrackWidthCoverageReport
)

PcbDrcSourceCoverage: TypeAlias = (
    PcbDifferentialPairRuleCoverageReport | PcbSignalPathRuleCoverageReport
)


@dataclass(frozen=True, slots=True)
class _PcbDrcSourceIdentity:
    source_inventory_sha256: Digest | None
    project_path: RepositoryPath | None
    project_sha256: Digest | None
    rules_path: RepositoryPath | None
    rules_sha256: Digest | None
    native_summary_path: RepositoryPath | None
    native_summary_sha256: Digest | None
    native_drc_path: RepositoryPath | None
    native_drc_sha256: Digest | None


def validate_pcb_source_consistency(
    reports: tuple[PcbSourceCoverage, ...],
    *,
    drc_reports: tuple[PcbDrcSourceCoverage, ...],
    source_hashes: PathDigestInventory,
    report_netlist_sha256: Digest | None,
    netlist_reports: tuple[PcbNetlistSourceCoverage, ...],
) -> None:
    """Reject aggregate PCB evidence that combines different source or tool identities."""
    comparable_reports = tuple(item for item in reports if not is_source_identity_blocked(item))
    _require_one_value(
        "board path",
        tuple(item.board_path for item in comparable_reports),
    )
    _require_one_value(
        "board SHA-256",
        tuple(item.board_sha256 for item in comparable_reports),
    )
    _require_one_value(
        "KiCad version",
        tuple(item.kicad_version for item in comparable_reports),
    )
    _require_one_value("native image", tuple(item.image for item in comparable_reports))
    _validate_scanned_board_sources(comparable_reports, source_hashes)
    _validate_scanned_drc_sources(drc_reports, source_hashes)
    for name, item in zip(
        (
            "PCB component inventory",
            "PCB decoupling",
            "PCB keepout",
            "PCB protection-path",
            "PCB reference-plane",
            "PCB RF antenna",
            "PCB switching-loop",
            "PCB touch-clearance",
            "PCB thermal-via",
            "PCB track-width",
        ),
        netlist_reports,
        strict=True,
    ):
        if name == "PCB component inventory" and is_source_identity_blocked(item):
            continue
        required_statuses = (
            frozenset({"COMPLETE"})
            if name == "PCB component inventory"
            else frozenset({"COMPLETE", "INCOMPLETE"})
        )
        if item.netlist_sha256 is None and item.status not in required_statuses:
            continue
        if report_netlist_sha256 is None or item.netlist_sha256 != report_netlist_sha256:
            raise ValueError(f"{name} coverage must use this report's native netlist")


def _validate_scanned_board_sources(
    reports: tuple[PcbSourceCoverage, ...],
    source_hashes: Mapping[RepositoryPath, Digest],
) -> None:
    for report in reports:
        if report.status not in {"COMPLETE", "INCOMPLETE"}:
            continue
        if report.board_path is None or report.board_sha256 is None:
            raise ValueError("Scanned PCB coverage must identify its board source")
        if source_hashes.get(report.board_path) != report.board_sha256:
            raise ValueError("Scanned PCB coverage must match this report's board source hash")


def _validate_scanned_drc_sources(
    reports: tuple[PcbDrcSourceCoverage, ...],
    source_hashes: PathDigestInventory,
) -> None:
    scanned_reports = tuple(
        report for report in reports if report.status in {"COMPLETE", "INCOMPLETE"}
    )
    for report in scanned_reports:
        if not drc_coverage_matches_sources(report, source_hashes):
            raise ValueError("Scanned PCB DRC coverage must match this report's source inventory")

    identities = {
        _PcbDrcSourceIdentity(
            source_inventory_sha256=report.source_inventory_sha256,
            project_path=report.project_path,
            project_sha256=report.project_sha256,
            rules_path=report.rules_path,
            rules_sha256=report.rules_sha256,
            native_summary_path=report.native_summary_path,
            native_summary_sha256=report.native_summary_sha256,
            native_drc_path=report.native_drc_path,
            native_drc_sha256=report.native_drc_sha256,
        )
        for report in scanned_reports
    }
    if len(identities) > 1:
        raise ValueError("Scanned PCB DRC coverage must share one source inventory and receipt")


def is_source_identity_blocked(report: PcbSourceCoverage) -> bool:
    if report.status != "BLOCKED":
        return False
    return report.issue is not None and report.issue.startswith(
        (
            "PCB component inventory does not bind the current native netlist",
            "PCB component inventory board digest differs from the current source",
            "PCB component inventory board freshness cannot be verified because current source hashes are unavailable",
            "Current source hashes do not include the inventory board source",
        )
    )


def _require_one_value(name: str, values: tuple[str | None, ...]) -> None:
    observed = {value for value in values if value is not None}
    if len(observed) > 1:
        raise ValueError(f"PCB coverage reports must use one {name}")
