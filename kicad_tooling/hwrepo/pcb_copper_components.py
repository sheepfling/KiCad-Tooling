"""Bounded native copper-component extraction for board review views."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from types import MappingProxyType

from .model_primitives import Identifier
from .pcb_connectivity_observations import PcbTrackObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_copper_view_models import PcbCopperComponent, PcbCopperPad, PcbCopperZoneIsland
from .pcb_pad_union_find import PcbPadUnionFind

MAX_COMPONENT_PADS = 500
MAX_COMPONENT_TRACKS = 2000
MAX_COMPONENT_ZONES = 250
MAX_COMPONENT_VIAS = 500
MAX_COPPER_COMPONENTS = 200
MAX_COPPER_PADS = 2000
MAX_COPPER_TRACKS = 4000
MAX_COPPER_VIAS = 2000
MAX_COPPER_ZONES = 1000
MAX_ZONE_CONTOUR_POINTS = 50_000


@dataclass(frozen=True, slots=True)
class PcbCopperComponentsForPads:
    components: tuple[PcbCopperComponent, ...]
    component_id_by_casefolded_pad: Mapping[str, Identifier]

    def __post_init__(self) -> None:
        object.__setattr__(self, "components", tuple(self.components))
        object.__setattr__(
            self,
            "component_id_by_casefolded_pad",
            MappingProxyType(dict(self.component_id_by_casefolded_pad)),
        )


def _component_tracks(
    tracks: tuple[PcbTrackObservation, ...],
    pad_references: AbstractSet[str],
    via_ids: AbstractSet[str],
) -> tuple[PcbTrackObservation, ...]:
    by_id = {item.uuid.casefold(): item for item in tracks}
    selected: set[str] = set()
    for track in tracks:
        if any(
            pad.casefold() in pad_references for pad in (*track.start_pads, *track.end_pads)
        ) or any(via in via_ids for via in (*track.start_vias, *track.end_vias)):
            selected.add(track.uuid.casefold())
    if len(selected) > MAX_COMPONENT_TRACKS:
        raise ValueError("Selected copper view has too many native tracks")
    pending = deque(sorted(selected))
    while pending:
        track_id = pending.popleft()
        track = by_id[track_id]
        for neighbor in (*track.start_tracks, *track.end_tracks):
            key = neighbor.casefold()
            if key in by_id and key not in selected:
                selected.add(key)
                if len(selected) > MAX_COMPONENT_TRACKS:
                    raise ValueError("Selected copper view has too many native tracks")
                pending.append(key)
    return tuple(sorted((by_id[item] for item in selected), key=lambda item: item.uuid.casefold()))


def copper_components_for_pads(
    snapshot: PcbConnectivitySnapshot, pad_references: Iterable[str]
) -> PcbCopperComponentsForPads:
    """Capture complete retained copper groups containing the selected exact pads."""
    pad_groups = PcbPadUnionFind(snapshot.pads)
    endpoint_roots = {root for reference in pad_references if (root := pad_groups.find(reference))}
    root_by_pad = {item.pad.casefold(): pad_groups.find(item.pad) for item in snapshot.pads}
    roots = sorted(
        endpoint_roots,
        key=lambda root: min(
            item.pad.casefold()
            for item in snapshot.pads
            if root_by_pad[item.pad.casefold()] == root
        ),
    )
    if len(roots) > MAX_COPPER_COMPONENTS:
        raise ValueError("Selected copper view has too many disconnected groups")
    zone_index = {(item.uuid.casefold(), item.layer.casefold()): item for item in snapshot.zones}
    via_index = {item.id: item for item in snapshot.vias}
    components: list[PcbCopperComponent] = []
    component_by_pad: dict[str, Identifier] = {}
    total_pads = total_tracks = total_vias = total_zones = total_contour_points = 0

    for index, root in enumerate(roots, start=1):
        component_id: Identifier = f"copper-group-{index}"
        pads = tuple(
            sorted(
                (item for item in snapshot.pads if root_by_pad[item.pad.casefold()] == root),
                key=lambda item: item.pad.casefold(),
            )
        )
        if len(pads) > MAX_COMPONENT_PADS:
            raise ValueError("Selected copper view has too many connected pads")
        pad_refs = {item.pad.casefold() for item in pads}
        via_ids = {via for item in pads for via in item.connected_vias}
        tracks = _component_tracks(snapshot.tracks, pad_refs, via_ids)
        via_ids.update(via for item in tracks for via in (*item.start_vias, *item.end_vias))
        if len(via_ids) > MAX_COMPONENT_VIAS:
            raise ValueError("Selected copper view has too many vias")
        vias = tuple(
            sorted((via_index[item] for item in via_ids if item in via_index), key=lambda x: x.id)
        )
        islands = {
            (item.uuid.casefold(), item.layer.casefold(), item.island_index)
            for pad in pads
            for item in pad.connected_islands
        }
        if len(islands) > MAX_COMPONENT_ZONES:
            raise ValueError("Selected copper view has too many filled islands")
        contour_points = sum(
            len(zone_index[(uuid, layer)].filled_islands[island].outline_nm)
            + sum(len(hole) for hole in zone_index[(uuid, layer)].filled_islands[island].holes_nm)
            for uuid, layer, island in islands
        )
        total_pads += len(pads)
        total_tracks += len(tracks)
        total_vias += len(vias)
        total_zones += len(islands)
        total_contour_points += contour_points
        if total_pads > MAX_COPPER_PADS or total_tracks > MAX_COPPER_TRACKS:
            raise ValueError("Selected copper view exceeds its native object limit")
        if total_vias > MAX_COPPER_VIAS or total_zones > MAX_COPPER_ZONES:
            raise ValueError("Selected copper view exceeds its native object limit")
        if (
            contour_points > MAX_ZONE_CONTOUR_POINTS
            or total_contour_points > MAX_ZONE_CONTOUR_POINTS
        ):
            raise ValueError("Selected copper view has too many filled-zone contour points")
        zones = tuple(
            PcbCopperZoneIsland(
                uuid=zone_index[(uuid, layer)].uuid,
                layer=zone_index[(uuid, layer)].layer,
                name=zone_index[(uuid, layer)].name,
                net=zone_index[(uuid, layer)].net,
                island_index=island,
                outline_nm=zone_index[(uuid, layer)].filled_islands[island].outline_nm,
                holes_nm=zone_index[(uuid, layer)].filled_islands[island].holes_nm,
            )
            for uuid, layer, island in sorted(islands)
        )
        components.append(
            PcbCopperComponent(
                id=component_id,
                pads=tuple(
                    PcbCopperPad(
                        pad=item.pad,
                        net=item.net,
                        footprint=item.footprint,
                        dnp=item.dnp,
                        positions_nm=item.positions_nm,
                    )
                    for item in pads
                ),
                tracks=tracks,
                vias=vias,
                zones=zones,
            )
        )
        component_by_pad.update({item.pad.casefold(): component_id for item in pads})
    return PcbCopperComponentsForPads(
        components=tuple(components),
        component_id_by_casefolded_pad=component_by_pad,
    )
