"""Typed candidate evidence for authored PCB thermal-via coverage."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_thermal_via_records import (
    PcbThermalViaCoverageEntry,
    PcbThermalViaCoverageReport,
)

RULE_ID: DesignLintRuleId = "pcb.thermal_via_coverage"


@dataclass(frozen=True, slots=True)
class PcbThermalViaFindingEvidence:
    """Either one failed authored requirement or a blocked source-bound scan."""

    report: PcbThermalViaCoverageReport
    entry: PcbThermalViaCoverageEntry | None = None

    def __post_init__(self) -> None:
        if self.entry is None:
            if self.report.status != "BLOCKED":
                raise ValueError("Thermal-via evidence without an entry must be blocked")
        elif (
            self.report.status not in {"COMPLETE", "INCOMPLETE"}
            or self.entry not in self.report.entries
            or self.entry.status != "INCOMPLETE"
        ):
            raise ValueError("Thermal-via finding must retain one incomplete scanned entry")


def project_pcb_thermal_via_evidence(
    source: PcbThermalViaFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project exact map, PCB snapshot, and per-via dispositions into stable evidence."""
    report = source.report
    entry = source.entry
    evidence: dict[str, tuple[str, ...]] = {
        "coverage_status": (report.status,),
        "map_sha256": () if report.map_sha256 is None else (report.map_sha256,),
        "board_path": () if report.board_path is None else (report.board_path,),
        "board_sha256": () if report.board_sha256 is None else (report.board_sha256,),
        "snapshot_path": () if report.snapshot_path is None else (report.snapshot_path,),
        "snapshot_sha256": () if report.snapshot_sha256 is None else (report.snapshot_sha256,),
        "probe_sha256": () if report.probe_sha256 is None else (report.probe_sha256,),
        "kicad_version": () if report.kicad_version is None else (report.kicad_version,),
        "image": () if report.image is None else (report.image,),
        "netlist_sha256": () if report.netlist_sha256 is None else (report.netlist_sha256,),
        "issue": () if report.issue is None else (report.issue,),
    }
    if entry is not None:
        evidence.update(
            {
                "requirement_id": (entry.id,),
                "reference": (entry.reference,),
                "expected_footprint": (entry.expected_footprint,),
                "observed_footprint": (
                    () if entry.observed_footprint is None else (entry.observed_footprint,)
                ),
                "pad": (entry.pad,),
                "expected_net": (entry.expected_net,),
                "schematic_net": () if entry.schematic_net is None else (entry.schematic_net,),
                "observed_net": () if entry.observed_net is None else (entry.observed_net,),
                "required_copper_stack": entry.required_copper_stack,
                "observed_copper_stack": entry.observed_copper_stack,
                "minimum_connected_through_vias": (str(entry.minimum_connected_through_vias),),
                "connected_via_count": (str(entry.connected_via_count),),
                "radius_um": (str(entry.radius_um),),
                "vias": tuple(
                    f"{item.id}:{item.disposition}:multiplicity={item.multiplicity}"
                    for item in entry.vias
                ),
                "issues": entry.issues,
            }
        )
        if entry.require_layer_specific_via_dimensions:
            evidence["layer_specific_via_dimensions"] = ("required",)
        for name in (
            "minimum_via_diameter_um",
            "minimum_via_drill_um",
            "minimum_via_annular_ring_um",
            "minimum_via_spread_um2",
            "via_spread_area_twice_nm2",
            "maximum_via_centroid_offset_um",
        ):
            value = getattr(entry, name)
            if value is not None:
                evidence[name] = (str(value),)
        if entry.required_direct_plane_layers is not None:
            evidence["required_direct_plane_layers"] = entry.required_direct_plane_layers
            evidence["plane_zones_refilled"] = (str(entry.plane_zones_refilled),)
            evidence["direct_plane_islands"] = tuple(
                f"{item.uuid}:{item.layer}:{item.island_index}"
                for item in entry.direct_plane_islands
            )
        if entry.minimum_direct_plane_area_um2 is not None:
            evidence["minimum_direct_plane_area_um2"] = (str(entry.minimum_direct_plane_area_um2),)
            evidence["direct_plane_areas_twice_nm2"] = tuple(
                f"{layer}:{area}"
                for layer, area in sorted(entry.direct_plane_areas_twice_nm2.items())
            )
        if entry.shared_plane_pads is not None:
            evidence["shared_plane_pads"] = entry.shared_plane_pads
            evidence["plane_peers"] = tuple(
                f"{item.pad}:{','.join(item.shared_layers)}" for item in entry.plane_peers
            )
            evidence["peer_shared_islands"] = tuple(
                f"{peer.pad}:{item.uuid}:{item.layer}:{item.island_index}"
                for peer in entry.plane_peers
                for item in peer.shared_islands
            )
        if entry.require_common_plane_island:
            evidence["require_common_plane_island"] = ("true",)
        if entry.via_centroid_offset_squared is not None:
            evidence["via_centroid_offset_squared"] = tuple(
                map(str, entry.via_centroid_offset_squared)
            )
        if entry.minimum_occupied_quadrants is not None:
            evidence["minimum_occupied_quadrants"] = (str(entry.minimum_occupied_quadrants),)
            evidence["occupied_quadrants"] = entry.occupied_quadrants
        if entry.via_aspect_limit is not None:
            evidence["via_aspect_drill_depth_um"] = (str(entry.via_aspect_limit.drill_depth_um),)
            evidence["via_aspect_maximum_ratio_milli"] = (
                str(entry.via_aspect_limit.maximum_ratio_milli),
            )
        if entry.minimum_via_spacing_um is not None:
            evidence["minimum_via_spacing_um"] = (str(entry.minimum_via_spacing_um),)
        if entry.minimum_radius_um is not None:
            evidence["minimum_radius_um"] = (str(entry.minimum_radius_um),)
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class PcbThermalViaCandidate(Candidate):
    """Review candidate retaining the source report and exact authored requirement."""

    source_evidence: PcbThermalViaFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbThermalViaFindingEvidence,
    ) -> PcbThermalViaCandidate:
        projection = project_pcb_thermal_via_evidence(source_evidence)
        entry = source_evidence.entry
        subject = (
            "thermal-via source evidence"
            if entry is None
            else f"{entry.id}: {entry.pad} on {entry.expected_net}"
        )
        message = (
            "The configured thermal-via requirement could not be checked against the current "
            "native PCB evidence. Restore source-bound coverage before relying on this rule."
            if entry is None
            else "Review the exact project-authored pad, stack, radius, and connected through-via "
            "requirement. This check reports coverage only; it does not estimate thermal adequacy."
        )
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_pcb_thermal_via_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Thermal-via candidate must match its source-evidence projection")


def pcb_thermal_via_coverage_candidates(
    report: PcbThermalViaCoverageReport,
) -> tuple[PcbThermalViaCandidate, ...]:
    """Return findings for incomplete authored coverage or a blocked scan."""
    if report.status == "BLOCKED":
        return (
            PcbThermalViaCandidate.from_source_evidence(
                PcbThermalViaFindingEvidence(report=report)
            ),
        )
    if report.status not in {"COMPLETE", "INCOMPLETE"}:
        return ()
    return tuple(
        PcbThermalViaCandidate.from_source_evidence(
            PcbThermalViaFindingEvidence(report=report, entry=entry)
        )
        for entry in report.entries
        if entry.status == "INCOMPLETE"
    )
