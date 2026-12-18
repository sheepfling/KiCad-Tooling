"""Bounded minimum-cut screen for distinct via allocation after center losses."""

from collections import deque

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_return_via_neighbors import return_via_neighbors

MAX_CUT_EDGES = 20_000
MAX_CUT_ROOTS = 64
MAX_CUT_WORK = 20_000_000


def _forced_cut(
    neighbors: list[list[int]], demands: list[int], centers: int, root: int
) -> tuple[int, tuple[int, ...]]:
    """Find minimum Hall slack among subsets containing the given endpoint."""
    n = len(neighbors)
    source, sink = n + centers, n + centers + 1
    residual: list[dict[int, int]] = [{} for _ in range(sink + 1)]
    infinity = sum(demands) + centers + 1

    def edge(a: int, b: int, capacity: int) -> None:
        residual[a][b] = capacity
        residual[b][a] = 0

    for index, demand in enumerate(demands):
        edge(source, index, infinity if index == root else demand)
        for center in neighbors[index]:
            edge(index, n + center, infinity)
    for center in range(centers):
        edge(n + center, sink, 1)

    flow = 0
    while True:
        previous = {source: -1}
        pending = deque([source])
        while pending and sink not in previous:
            current = pending.popleft()
            for other, capacity in residual[current].items():
                if capacity and other not in previous:
                    previous[other] = current
                    pending.append(other)
        if sink not in previous:
            break
        current = sink
        amount = infinity
        while current != source:
            parent = previous[current]
            amount = min(amount, residual[parent][current])
            current = parent
        current = sink
        while current != source:
            parent = previous[current]
            residual[parent][current] -= amount
            residual[current][parent] += amount
            current = parent
        flow += amount
    subset = tuple(index for index in range(n) if index in previous)
    slack = len({center for index in subset for center in neighbors[index]}) - sum(
        demands[index] for index in subset
    )
    assert flow == sum(demands) + slack
    return slack, subset


def pcb_return_via_loss_cut(
    check_id: str,
    snapshot: PcbConnectivitySnapshot,
    endpoints: tuple[str, ...],
    vias: list[PcbViaObservation],
    maximum_nm: int,
    minimum_count: int,
    count_overrides: dict[str, int],
    distance_overrides: dict[str, int],
    require_same_net: bool,
    loss_count: int,
) -> ElectricalCheck:
    """Check all endpoint subsets through forced minimum cuts."""
    center_count = len({(via.x_nm, via.y_nm) for via in vias})
    if len(endpoints) > MAX_CUT_ROOTS or len(endpoints) * center_count > MAX_CUT_EDGES:
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Via allocation candidate graph exceeds the review budget.",
        )
    adjacency = return_via_neighbors(
        snapshot, endpoints, vias, maximum_nm, distance_overrides, require_same_net
    )
    if adjacency is None or not endpoints:
        return ElectricalCheck(
            id=check_id, status="NOT_RUN", detail="Physical endpoint centers are incomplete."
        )
    centers, neighbors = adjacency
    edges = len(centers) + sum(map(len, neighbors))
    if (
        len(endpoints) > MAX_CUT_ROOTS
        or edges > MAX_CUT_EDGES
        or len(endpoints) * len(centers) * edges > MAX_CUT_WORK
    ):
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Via allocation cut graph exceeds the review budget.",
        )
    overrides = {key.casefold(): value for key, value in count_overrides.items()}
    demands = [overrides.get(endpoint.casefold(), minimum_count) for endpoint in endpoints]
    worst: tuple[int, tuple[int, ...]] | None = None
    for root in range(len(endpoints)):
        candidate = _forced_cut(neighbors, demands, len(centers), root)
        if worst is None or candidate < worst:
            worst = candidate
        if candidate[0] < loss_count:
            subset = ", ".join(endpoints[index] for index in candidate[1])
            return ElectricalCheck(
                id=check_id,
                status="FAIL",
                detail=f"Endpoint subset {subset} has only {candidate[0]} spare distinct centers; {loss_count} losses required.",
            )
    assert worst is not None
    return ElectricalCheck(
        id=check_id,
        status="PASS",
        detail=f"Minimum endpoint-subset spare capacity is {worst[0]} centers, covering {loss_count} losses. "
        "Geometric allocation only; current sharing is unverified.",
    )
