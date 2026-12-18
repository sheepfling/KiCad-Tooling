"""Shared geometric endpoint-to-via adjacency for allocation screens."""

from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def return_via_neighbors(
    snapshot: PcbConnectivitySnapshot,
    endpoints: tuple[str, ...],
    vias: list[PcbViaObservation],
    maximum_nm: int,
    distance_overrides: dict[str, int] | None,
    require_same_net: bool,
) -> tuple[list[tuple[int, int]], list[list[int]]] | None:
    """Return distinct centers and reachable center indexes, or missing pad evidence."""
    pads = {pad.pad.casefold(): pad for pad in snapshot.pads}
    centers = sorted({(via.x_nm, via.y_nm) for via in vias})
    distances = {key.casefold(): value for key, value in (distance_overrides or {}).items()}
    neighbors: list[list[int]] = []
    for endpoint in endpoints:
        pad = pads.get(endpoint.casefold())
        if pad is None or len(pad.positions_nm) != 1 or pad.physical_count != 1:
            return None
        x, y = pad.positions_nm[0]
        radius = distances.get(endpoint.casefold(), maximum_nm)
        matching = {(via.x_nm, via.y_nm) for via in vias if via.net == pad.net}
        neighbors.append(
            [
                index
                for index, (cx, cy) in enumerate(centers)
                if (cx - x) ** 2 + (cy - y) ** 2 <= radius**2
                and (not require_same_net or pad.net is not None and (cx, cy) in matching)
            ]
        )
    return centers, neighbors
