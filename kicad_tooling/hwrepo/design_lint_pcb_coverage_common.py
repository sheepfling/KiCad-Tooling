"""Shared source evidence and report construction for PCB geometry checks."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel

from .command_evidence_models import CommandEvidence
from .models import Digest
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot

PcbRuleMode = Literal["review", "block", "off"]
MapModel = TypeVar("MapModel", bound=BaseModel)
ReportModel = TypeVar("ReportModel", bound=BaseModel)


class CoverageEntry(Protocol):
    @property
    def status(self) -> str: ...


@dataclass(frozen=True, slots=True)
class PcbGeometrySourceEvidence:
    """Native and source-bound inputs shared by deterministic PCB coverage checks."""

    board_path: str
    board_sha256: str
    snapshot_relative_path: str
    snapshot_path: Path
    snapshot_sha256: str
    probe_sha256: str
    snapshot: PcbConnectivitySnapshot
    command: CommandEvidence
    command_path: Path
    command_sha256: str


def map_sha256(requirements: BaseModel) -> str:
    """Hash the normalized project-authored requirements for report binding."""
    from .pcb_decoupling_models import PcbDecouplingMap
    from .pcb_thermal_via_models import PcbThermalViaMap
    from .pcb_track_width_models import PcbTrackWidthMap

    excluded: Any = set[str]()
    if isinstance(requirements, PcbTrackWidthMap):
        excluded = {
            "requirements": {
                index: {
                    name
                    for name in (
                        "current_screen",
                        "cross_section_screen",
                        "maximum_width_loss_nm",
                        "width_loss_basis",
                        "copper_layers",
                        "maximum_width_um",
                        "maximum_width_gain_nm",
                        "width_gain_basis",
                        "geometry_kind",
                    )
                    if getattr(item, name) is None
                }
                for index, item in enumerate(requirements.requirements)
            }
        }
    if isinstance(requirements, PcbThermalViaMap):
        excluded = {
            "requirements": {
                index: {
                    name
                    for name in (
                        "minimum_via_spacing_um",
                        "minimum_radius_um",
                        "minimum_via_diameter_um",
                        "minimum_via_drill_um",
                        "via_aspect_limit",
                        "minimum_via_annular_ring_um",
                        "minimum_via_spread_um2",
                        "maximum_via_link_um",
                        "inner_via_radius_um",
                        "minimum_inner_vias",
                        "maximum_nearest_via_distance_um",
                        "maximum_via_centroid_offset_um",
                        "required_direct_plane_layers",
                        "shared_plane_pads",
                        "minimum_direct_plane_area_um2",
                        "minimum_occupied_quadrants",
                    )
                    if getattr(item, name) is None
                }
                for index, item in enumerate(requirements.requirements)
            }
        }
        for index, item in enumerate(requirements.requirements):
            if not item.require_common_plane_island:
                excluded["requirements"][index].add("require_common_plane_island")
    if isinstance(requirements, PcbDecouplingMap):
        fields: dict[str | int, Any] = {}
        if not requirements.require_schematic_match:
            fields["require_schematic_match"] = True
        if not requirements.require_schematic_coverage:
            fields["require_schematic_coverage"] = True
        fields["requirements"] = {
            index: {
                name
                for name in (
                    "max_return_pad_distance_um",
                    "max_combined_pad_distance_um",
                    "min_return_vias_within_distance",
                    "return_via_kinds",
                    "return_via_spans",
                    "minimum_capacitors",
                    "min_distinct_bank_return_vias",
                    "min_bank_return_via_spacing_um",
                )
                if getattr(item, name) is None
            }
            | ({"pad_distance_mode"} if item.pad_distance_mode == "nearest" else set())
            for index, item in enumerate(requirements.requirements)
        }
        excluded = fields
    return hashlib.sha256(
        requirements.model_dump_json(exclude=excluded).encode("utf-8")
    ).hexdigest()


def geometry_coverage_report(
    report_type: type[ReportModel],
    requirements: BaseModel,
    mode: PcbRuleMode,
    entries: tuple[CoverageEntry, ...],
    evidence: PcbGeometrySourceEvidence,
    netlist_sha256: Digest,
) -> ReportModel:
    """Construct a source-bound report after the native evidence gate passes."""
    return report_type.model_validate(
        {
            "status": "COMPLETE"
            if all(item.status == "COMPLETE" for item in entries)
            else "INCOMPLETE",
            "mode": mode,
            "map_sha256": map_sha256(requirements),
            "board_path": evidence.board_path,
            "board_sha256": evidence.board_sha256,
            "snapshot_path": evidence.snapshot_relative_path,
            "snapshot_sha256": evidence.snapshot_sha256,
            "probe_sha256": evidence.probe_sha256,
            "kicad_version": evidence.snapshot.kicad_version,
            "image": evidence.snapshot.image,
            "netlist_sha256": netlist_sha256,
            "entries": entries,
        }
    )
