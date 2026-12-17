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
                if requirement.net == "*"
                or (item.net is not None and item.net.casefold() == requirement.net.casefold())
            ),
            key=lambda item: item.uuid.casefold(),
        )
        tracks = tuple(
            PcbTrackWidthMeasurement(
                track_uuid=item.uuid,
                layer=item.layer,
                width_nm=item.width_nm,
                minimum_width_um=requirement.minimum_width_um,
                start_nm=item.start_nm,
                end_nm=item.end_nm,
                maximum_width_loss_nm=requirement.maximum_width_loss_nm or 0,
                below_minimum=item.width_nm - (requirement.maximum_width_loss_nm or 0)
                < requirement.minimum_width_um * 1000,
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
        entries.append(
            PcbTrackWidthCoverageEntry(
                id=requirement.id,
                status="COMPLETE" if tracks else "INCOMPLETE",
                basis=requirement.basis,
                net=requirement.net,
                minimum_width_um=requirement.minimum_width_um,
                maximum_width_loss_nm=requirement.maximum_width_loss_nm,
                width_loss_basis=requirement.width_loss_basis,
                tracks=tracks,
                issues=issues,
            )
        )
    return tuple(entries)
