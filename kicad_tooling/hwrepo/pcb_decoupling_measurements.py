"""Native pad-center and connected-via measurements for decoupling."""

from collections.abc import Mapping
from typing import Literal

from .pcb_connectivity_observations import PcbPadConnectivityObservation, PcbViaObservation
from .pcb_decoupling_models import PcbDecouplingViaKind
from .pcb_decoupling_via_scope import via_in_scope


def pad_center_distance_squared(
    first: PcbPadConnectivityObservation | None,
    second: PcbPadConnectivityObservation | None,
    mode: Literal["nearest", "farthest", "single"] = "nearest",
) -> int | None:
    if first is None or second is None or not first.positions_nm or not second.positions_nm:
        return None
    if mode == "single" and (
        len(first.positions_nm) != 1
        or len(second.positions_nm) != 1
        or first.physical_count != 1
        or second.physical_count != 1
    ):
        return None
    distances = (
        (x1 - x2) ** 2 + (y1 - y2) ** 2
        for x1, y1 in first.positions_nm
        for x2, y2 in second.positions_nm
    )
    return min(distances) if mode == "nearest" else max(distances)


def nearest_connected_via(
    pad: PcbPadConnectivityObservation | None,
    vias: Mapping[str, PcbViaObservation],
    limit_nm: int | None,
    kinds: tuple[PcbDecouplingViaKind, ...] | None,
    spans: tuple[tuple[str, str], ...] | None,
    mounting_side: str | None = None,
    allowed_vias: set[str] | None = None,
) -> tuple[int, str | None, int | None, tuple[str, ...]]:
    if pad is None:
        return 0, None, None, ()
    if len(pad.positions_nm) != 1 or pad.physical_count != 1:
        return len(pad.connected_vias), None, None, ()
    measurements = [
        (
            min((x - via.x_nm) ** 2 + (y - via.y_nm) ** 2 for x, y in pad.positions_nm),
            via_id,
        )
        for via_id in pad.connected_vias
        if (allowed_vias is None or via_id in allowed_vias)
        and (via := vias.get(via_id)) is not None
        and via_in_scope(via, kinds, spans, mounting_side)
    ]
    if not measurements:
        return len(pad.connected_vias), None, None, ()
    distance_squared, via_id = min(measurements)
    by_center: dict[tuple[int, int], str] = {}
    for distance, identity in measurements:
        if limit_nm is None or distance > limit_nm**2:
            continue
        via = vias[identity]
        center = (via.x_nm, via.y_nm)
        by_center[center] = min(identity, by_center.get(center, identity))
    nearby = tuple(sorted(by_center.values()))
    return len(pad.connected_vias), via_id, distance_squared, nearby
