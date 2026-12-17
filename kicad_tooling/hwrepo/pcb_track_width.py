"""Deterministic review of project-mapped native PCB track widths."""

from __future__ import annotations

from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_track_width_models import (
    PcbTrackWidthCoverageEntry,
    PcbTrackWidthMap,
    PcbTrackWidthMeasurement,
)


def pcb_track_width_entries(
    specification: PcbTrackWidthMap,
    snapshot: PcbConnectivitySnapshot,
) -> tuple[PcbTrackWidthCoverageEntry, ...]:
    """Compare native track widths with authored exact-net or board-wide screens."""
    entries: list[PcbTrackWidthCoverageEntry] = []
    for requirement in specification.requirements:
        observed = sorted(
            (
                item
                for item in snapshot.tracks
                if (
                    requirement.net == "*"
                    or (item.net is not None and item.net.casefold() == requirement.net.casefold())
                )
                and (requirement.copper_layers is None or item.layer in requirement.copper_layers)
                and (
                    requirement.geometry_kind is None
                    or item.geometry_kind == requirement.geometry_kind
                )
            ),
            key=lambda item: item.uuid.casefold(),
        )
        tracks = tuple(
            PcbTrackWidthMeasurement(
                track_uuid=item.uuid,
                net=item.net,
                layer=item.layer,
                width_nm=item.width_nm,
                minimum_width_um=requirement.effective_minimum_width_um,
                start_nm=item.start_nm,
                end_nm=item.end_nm,
                maximum_width_loss_nm=requirement.maximum_width_loss_nm or 0,
                maximum_width_um=requirement.maximum_width_um,
                maximum_width_gain_nm=requirement.maximum_width_gain_nm or 0,
                above_maximum=(
                    requirement.maximum_width_um is not None
                    and item.width_nm + (requirement.maximum_width_gain_nm or 0)
                    > requirement.maximum_width_um * 1000
                ),
                geometry_kind=item.geometry_kind,
                arc_mid_nm=item.arc_mid_nm,
                arc_length_nm=item.arc_length_nm,
                below_minimum=item.width_nm - (requirement.maximum_width_loss_nm or 0)
                < requirement.effective_minimum_width_um * 1000,
            )
            for item in observed
        )
        issues = (
            ()
            if tracks
            else (
                (
                    "No native track items were observed on the board-wide screen; "
                    "there may be no routed copper"
                    if requirement.net == "*"
                    else f"No native track items were observed on mapped net {requirement.net}; "
                    + "the route may be zone-only or outside this track-width screen"
                ),
            )
        )
        if requirement.copper_layers is not None:
            missing = sorted(set(requirement.copper_layers) - {item.layer for item in tracks})
            if missing:
                issues += (
                    "No native tracks were observed on requested copper layers: "
                    + ", ".join(missing),
                )
        if requirement.geometry_kind is not None:
            unknown = any(
                item.geometry_kind is None
                and (
                    requirement.net == "*"
                    or (item.net or "").casefold() == requirement.net.casefold()
                )
                and (requirement.copper_layers is None or item.layer in requirement.copper_layers)
                for item in snapshot.tracks
            )
            if unknown:
                issues += ("Native track geometry kind is unknown within the requested scope",)
        entries.append(
            PcbTrackWidthCoverageEntry(
                id=requirement.id,
                status="COMPLETE" if tracks and not issues else "INCOMPLETE",
                basis=requirement.basis,
                net=requirement.net,
                minimum_width_um=requirement.effective_minimum_width_um,
                current_screen=requirement.current_screen,
                cross_section_screen=requirement.cross_section_screen,
                authored_minimum_width_um=requirement.minimum_width_um
                if requirement.current_screen or requirement.cross_section_screen
                else None,
                maximum_width_loss_nm=requirement.maximum_width_loss_nm,
                width_loss_basis=requirement.width_loss_basis,
                copper_layers=requirement.copper_layers,
                maximum_width_um=requirement.maximum_width_um,
                maximum_width_gain_nm=requirement.maximum_width_gain_nm,
                width_gain_basis=requirement.width_gain_basis,
                geometry_kind=requirement.geometry_kind,
                tracks=tracks,
                issues=issues,
            )
        )
    return tuple(entries)
