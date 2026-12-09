"""Conservative source-bound PCB screen for vias inside package-body hulls."""

from __future__ import annotations

import hashlib
import json
from fnmatch import fnmatchcase

from .design_lint_types import Candidate
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_via_under_body_models import PcbViaUnderBodyConfig


def _point_in_ring(x: int, y: int, ring: tuple[tuple[int, int], ...]) -> bool:
    inside = False
    for index, (x1, y1) in enumerate(ring):
        x2, y2 = ring[(index + 1) % len(ring)]
        dx, dy = x2 - x1, y2 - y1
        cross = dx * (y - y1) - dy * (x - x1)
        if cross == 0 and min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2):
            return True
        if (y1 > y) != (y2 > y) and ((dy > 0 and cross > 0) or (dy < 0 and cross < 0)):
            inside = not inside
    return inside


def _circle_intersects_ring(
    x: int,
    y: int,
    radius: int,
    ring: tuple[tuple[int, int], ...],
) -> bool:
    if _point_in_ring(x, y, ring):
        return True
    radius_squared = radius * radius
    for index, (x1, y1) in enumerate(ring):
        x2, y2 = ring[(index + 1) % len(ring)]
        dx, dy = x2 - x1, y2 - y1
        px, py = x - x1, y - y1
        length_squared = dx * dx + dy * dy
        projection = px * dx + py * dy
        if projection <= 0:
            if px * px + py * py <= radius_squared:
                return True
        elif projection >= length_squared:
            qx, qy = x - x2, y - y2
            if qx * qx + qy * qy <= radius_squared:
                return True
        else:
            cross = dx * py - dy * px
            if cross * cross <= radius_squared * length_squared:
                return True
    return False


def _matches_scope(
    footprint_name: str,
    reference: str,
    config: PcbViaUnderBodyConfig,
) -> bool:
    reference_key = reference.casefold()
    if reference_key in {item.casefold() for item in config.exclude_references}:
        return False
    if reference_key in {item.casefold() for item in config.include_references}:
        return True
    return any(
        fnmatchcase(footprint_name.casefold(), pattern.casefold())
        for pattern in config.footprint_patterns
    )


def _source_evidence(
    snapshot: PcbConnectivitySnapshot,
    board_sha256: str,
    snapshot_sha256: str,
) -> dict[str, tuple[str, ...]]:
    return {
        "board_sha256": (board_sha256,),
        "snapshot_sha256": (snapshot_sha256,),
        "probe_sha256": (snapshot.probe_sha256,),
        "kicad_version": (snapshot.kicad_version,),
        "image": (snapshot.image,),
    }


def pcb_via_under_body_unavailable_candidate(
    board_path: str,
    issue: str,
    board_sha256: str | None = None,
) -> Candidate:
    """Keep missing native geometry visible instead of treating it as a clean scan."""
    evidence: dict[str, tuple[str, ...]] = {"board_path": (board_path,), "issue": (issue,)}
    if board_sha256 is not None:
        evidence["board_sha256"] = (board_sha256,)
    return Candidate(
        rule_id="pcb.via_under_body",
        subject=f"{board_path}:native-geometry",
        message=(
            "Via-under-body screening is incomplete because source-bound native PCB geometry "
            "could not be captured."
        ),
        evidence=evidence,
    )


def pcb_via_under_body_candidates(
    snapshot: PcbConnectivitySnapshot,
    *,
    board_sha256: str,
    snapshot_sha256: str,
    config: PcbViaUnderBodyConfig | None = None,
) -> tuple[Candidate, ...]:
    """Prompt review for vias overlapping scoped package Fab/courtyard hulls."""
    if board_sha256 != snapshot.board_sha256:
        raise ValueError("Via-under-body board hash must match its native snapshot")
    selected_config = config or PcbViaUnderBodyConfig()
    evidence_base = {
        **_source_evidence(snapshot, board_sha256, snapshot_sha256),
        "scope_config_sha256": (
            hashlib.sha256(selected_config.model_dump_json().encode("utf-8")).hexdigest(),
        ),
        "footprint_patterns": selected_config.footprint_patterns,
        "include_references": selected_config.include_references,
        "exclude_references": selected_config.exclude_references,
        "courtyard_fallback": (str(selected_config.fallback_to_courtyard).lower(),),
    }
    outlines = {
        (item.reference.casefold(), item.source): item
        for item in snapshot.footprint_outlines
    }
    findings: list[Candidate] = []
    for footprint in snapshot.footprints:
        if footprint.dnp or not _matches_scope(
            footprint.footprint, footprint.reference, selected_config
        ):
            continue
        fab = outlines.get((footprint.reference.casefold(), "fab"))
        courtyard = outlines.get((footprint.reference.casefold(), "courtyard"))
        outline = fab or (courtyard if selected_config.fallback_to_courtyard else None)
        if outline is None:
            outline_issue = (
                "no Fab hull and no enabled courtyard fallback"
                if courtyard is None
                else "Fab hull absent and courtyard fallback disabled"
            )
            evidence = {
                **evidence_base,
                "footprint_reference": (footprint.reference,),
                "footprint": (footprint.footprint,),
                "issue": (outline_issue,),
            }
            findings.append(
                Candidate(
                    rule_id="pcb.via_under_body",
                    subject=f"{footprint.reference}:body-outline",
                    message=(
                        "Body-overlap screening is incomplete because the selected footprint "
                        "has no usable Fab or courtyard hull evidence."
                    ),
                    evidence=evidence,
                )
            )
            continue
        for via in snapshot.vias:
            if not any(
                _circle_intersects_ring(via.x_nm, via.y_nm, via.diameter_nm // 2, ring)
                for ring in outline.outlines_nm
            ):
                continue
            evidence = {
                **evidence_base,
                "footprint_reference": (footprint.reference,),
                "footprint": (footprint.footprint,),
                "outline_source": (outline.source,),
                "outline_sha256": (
                    hashlib.sha256(
                        json.dumps(outline.outlines_nm, separators=(",", ":")).encode("utf-8")
                    ).hexdigest(),
                ),
                "via_id": (via.id,),
                "via_net": (via.net or "<unconnected>",),
                "via_position_nm": (f"{via.x_nm},{via.y_nm}",),
                "via_diameter_nm": (str(via.diameter_nm),),
            }
            findings.append(
                Candidate(
                    rule_id="pcb.via_under_body",
                    subject=f"{footprint.reference}:via:{via.id}",
                    message=(
                        f"Via {via.id[:12]} overlaps the {outline.source} hull of "
                        f"{footprint.reference} ({footprint.footprint}); review its assembly, "
                        "inspection, and rework implications."
                    ),
                    evidence=evidence,
                )
            )
    return tuple(sorted(findings, key=lambda item: item.subject.casefold()))
