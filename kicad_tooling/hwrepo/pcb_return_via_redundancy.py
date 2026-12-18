"""Screen geometric return-via graphs for single-center failures."""

from collections.abc import Iterator

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation


def _cut_centers(neighbors: list[list[int]]) -> tuple[int, set[int]]:
    """Count connected components and find articulation vertices by DFS."""
    size = len(neighbors)
    discovery = [-1] * size
    low = [-1] * size
    parent = [-1] * size
    children = [0] * size
    cuts: set[int] = set()
    clock = 0
    components = 0
    for root in range(size):
        if discovery[root] != -1:
            continue
        components += 1
        discovery[root] = low[root] = clock
        clock += 1
        stack: list[tuple[int, Iterator[int]]] = [(root, iter(neighbors[root]))]
        while stack:
            vertex, edges = stack[-1]
            other = next(edges, None)
            if other is not None:
                if discovery[other] == -1:
                    parent[other] = vertex
                    children[vertex] += 1
                    discovery[other] = low[other] = clock
                    clock += 1
                    stack.append((other, iter(neighbors[other])))
                elif other != parent[vertex]:
                    low[vertex] = min(low[vertex], discovery[other])
                continue
            stack.pop()
            ancestor = parent[vertex]
            if ancestor == -1:
                if children[vertex] > 1:
                    cuts.add(vertex)
            else:
                low[ancestor] = min(low[ancestor], low[vertex])
                if parent[ancestor] != -1 and low[vertex] >= discovery[ancestor]:
                    cuts.add(ancestor)
    return components, cuts


def pcb_return_via_redundancy(
    prefix: str,
    vias: list[PcbViaObservation],
    maximum_nm: int,
    *,
    shared_layers: bool = False,
    schema_version: int = 0,
) -> ElectricalCheck:
    """Require the center graph to survive removal of any one center."""
    check_id = f"{prefix}/{'shared-layer-' if shared_layers else ''}redundant-stitch-hops"
    if shared_layers and (schema_version < 18 or any(not via.layer_widths for via in vias)):
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Shared-layer redundancy requires schema 18 native layer widths.",
        )
    by_center: dict[tuple[int, int], set[str]] = {}
    for via in vias:
        center = (via.x_nm, via.y_nm)
        layers = {width.layer for width in via.layer_widths}
        if shared_layers and center in by_center and by_center[center] != layers:
            return ElectricalCheck(
                id=check_id,
                status="NOT_RUN",
                detail="Coincident vias with different layer spans require individual continuity evidence.",
            )
        by_center.setdefault(center, layers)
    centers = sorted(by_center)
    if len(centers) < 3:
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail="Redundant stitch hops require at least three distinct via centers.",
        )
    neighbors: list[list[int]] = [[] for _ in centers]
    for index, (x, y) in enumerate(centers):
        for other in range(index):
            ox, oy = centers[other]
            if (x - ox) ** 2 + (y - oy) ** 2 <= maximum_nm**2 and (
                not shared_layers or by_center[(x, y)] & by_center[(ox, oy)]
            ):
                neighbors[index].append(other)
                neighbors[other].append(index)
    components, cuts = _cut_centers(neighbors)
    return ElectricalCheck(
        id=check_id,
        status="PASS" if components == 1 and not cuts else "FAIL",
        detail=(
            f"Geometric hop graph has {components} components and {len(cuts)} "
            f"single-center bottlenecks at {maximum_nm} nm maximum hops. "
            + (f"First bottleneck: {centers[min(cuts)]}. " if cuts else "")
            + "This screen does not establish shared-layer continuity or current sharing."
        ),
    )
