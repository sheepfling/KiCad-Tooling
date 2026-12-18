"""Resolve thermal-via coverage against the current authored map and PCB source."""

from __future__ import annotations

from typing import Literal

from .design_lint_pcb_coverage_common import map_sha256 as authored_map_sha256
from .design_lint_policy_models import DesignLintPolicy
from .pcb_board_source_binding import pcb_board_source_matches
from .pcb_thermal_via_models import (
    PcbThermalViaMap,
)
from .pcb_thermal_via_records import (
    PcbThermalViaCoverageReport,
)
from .source_state_models import SourceHashInventory


def _entries_match_map(authored: PcbThermalViaMap, coverage: PcbThermalViaCoverageReport) -> bool:
    expected = {
        item.id: (
            item.reference,
            item.footprint,
            item.pad,
            item.net,
            item.copper_stack,
            item.minimum_connected_through_vias,
            item.radius_um,
            item.minimum_radius_um,
            item.minimum_via_spacing_um,
            item.minimum_via_diameter_um,
            item.minimum_via_drill_um,
            item.minimum_via_annular_ring_um,
            item.minimum_via_spread_um2,
            item.maximum_via_centroid_offset_um,
            item.required_direct_plane_layers,
            item.shared_plane_pads,
            item.minimum_direct_plane_area_um2,
        )
        for item in authored.requirements
    }
    observed = {
        item.id: (
            item.reference,
            item.expected_footprint,
            item.pad,
            item.expected_net,
            item.required_copper_stack,
            item.minimum_connected_through_vias,
            item.radius_um,
            item.minimum_radius_um,
            item.minimum_via_spacing_um,
            item.minimum_via_diameter_um,
            item.minimum_via_drill_um,
            item.minimum_via_annular_ring_um,
            item.minimum_via_spread_um2,
            item.maximum_via_centroid_offset_um,
            item.required_direct_plane_layers,
            item.shared_plane_pads,
            item.minimum_direct_plane_area_um2,
        )
        for item in coverage.entries
    }
    return len(coverage.entries) == len(expected) and observed == expected


def normalize_thermal_via_coverage(
    policy: DesignLintPolicy,
    *,
    source_hashes: SourceHashInventory,
    coverage: PcbThermalViaCoverageReport | None,
) -> PcbThermalViaCoverageReport:
    """Keep only coverage bound to the active map, current board, and selected mode."""
    authored = policy.pcb_thermal_via_map
    override = next(
        (item for item in policy.effective_rules if item.rule_id == "pcb.thermal_via_coverage"),
        None,
    )
    mode: Literal["review", "block", "off"] = "review" if override is None else override.mode
    map_digest = None if authored is None else authored_map_sha256(authored)
    if mode == "off":
        return PcbThermalViaCoverageReport(status="DISABLED", mode=mode, map_sha256=map_digest)
    if authored is None:
        if coverage is not None and coverage.status in {"COMPLETE", "INCOMPLETE"}:
            return PcbThermalViaCoverageReport(
                status="BLOCKED", issue="Thermal-via coverage has no current project-authored map"
            )
        return coverage or PcbThermalViaCoverageReport()
    if coverage is None:
        return PcbThermalViaCoverageReport(
            status="BLOCKED",
            mode=mode,
            map_sha256=map_digest,
            issue="Source-bound native PCB geometry was not supplied for the thermal-via map",
        )
    if coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        coverage.status in {"COMPLETE", "INCOMPLETE"} and coverage.map_sha256 != map_digest
    ):
        return PcbThermalViaCoverageReport(
            status="BLOCKED",
            mode=mode,
            map_sha256=map_digest,
            issue="Thermal-via coverage does not bind the current project-authored map",
        )
    if coverage.status in {"COMPLETE", "INCOMPLETE"} and not _entries_match_map(authored, coverage):
        return PcbThermalViaCoverageReport(
            status="BLOCKED",
            mode=mode,
            map_sha256=map_digest,
            issue="Thermal-via coverage rows do not match the current authored requirements",
        )
    if coverage.status in {"COMPLETE", "INCOMPLETE"} and not pcb_board_source_matches(
        coverage.board_path,
        coverage.board_sha256,
        source_hashes,
    ):
        return PcbThermalViaCoverageReport(
            status="BLOCKED",
            mode=mode,
            map_sha256=map_digest,
            issue="Thermal-via coverage differs from the current PCB source",
        )
    return coverage.model_copy(update={"mode": mode})
