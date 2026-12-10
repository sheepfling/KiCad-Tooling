"""Shared typed native PCB copper groups used by board visual reviews."""

from __future__ import annotations

from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel
from .pcb_connectivity_observations import PcbTrackObservation, PcbViaObservation


class PcbCopperPad(StrictModel):
    """One exact native pad in a selected copper component."""

    pad: Reference
    net: NetName | None
    footprint: NonEmptyText
    dnp: bool
    positions_nm: tuple[tuple[int, int], ...]


class PcbCopperZoneIsland(StrictModel):
    """One exact filled-zone island directly observed at a component pad."""

    uuid: Identifier
    layer: NonEmptyText
    name: str
    net: NetName | None
    island_index: int
    outline_nm: tuple[tuple[int, int], ...]
    holes_nm: tuple[tuple[tuple[int, int], ...], ...]


class PcbCopperComponent(StrictModel):
    """Pads and copper objects in one native pad-connected component."""

    id: Identifier
    pads: tuple[PcbCopperPad, ...]
    tracks: tuple[PcbTrackObservation, ...]
    vias: tuple[PcbViaObservation, ...]
    zones: tuple[PcbCopperZoneIsland, ...]
