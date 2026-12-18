"""Check whether local return-via counts can use distinct physical centers."""

from collections import deque

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_return_via_neighbors import return_via_neighbors


def pcb_return_via_allocation(
    prefix: str,
    snapshot: PcbConnectivitySnapshot,
    endpoints: tuple[str, ...],
    vias: list[PcbViaObservation],
    maximum_nm: int,
    minimum_count: int,
    count_overrides: dict[str, int] | None = None,
    distance_overrides: dict[str, int] | None = None,
    require_same_net: bool = False,
) -> ElectricalCheck:
    """Find a disjoint geometric allocation using augmenting paths."""
    check_id = f"{prefix}/distinct-endpoint-via-allocation"
    adjacency = return_via_neighbors(
        snapshot, endpoints, vias, maximum_nm, distance_overrides, require_same_net
    )
    if adjacency is None:
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Allocation requires one physical native center per pad.",
        )
    centers, neighbors = adjacency
    overrides = {key.casefold(): value for key, value in (count_overrides or {}).items()}
    required = sum(overrides.get(endpoint.casefold(), minimum_count) for endpoint in endpoints)
    if required > len(centers):
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail=f"{required} distinct via centers required; only {len(centers)} available.",
        )
    slot_endpoints = [
        index
        for index, endpoint in enumerate(endpoints)
        for _ in range(overrides.get(endpoint.casefold(), minimum_count))
    ]
    owners: dict[int, int] = {}

    def assign(slot: int) -> bool:
        pending = deque([slot])
        previous: dict[int, tuple[int, int] | None] = {slot: None}
        visited: set[int] = set()
        while pending:
            current = pending.popleft()
            for center in neighbors[slot_endpoints[current]]:
                if center in visited:
                    continue
                visited.add(center)
                if center not in owners:
                    while True:
                        owners[center] = current
                        step = previous[current]
                        if step is None:
                            return True
                        current, center = step
                owner = owners[center]
                if owner not in previous:
                    previous[owner] = (current, center)
                    pending.append(owner)
        return False

    unmatched = [slot for slot in range(required) if not assign(slot)]
    matched = required - len(unmatched)
    bottleneck = ""
    if unmatched:
        slots = set(unmatched)
        reachable_centers: set[int] = set()
        pending = deque(unmatched)
        while pending:
            slot = pending.popleft()
            for center in neighbors[slot_endpoints[slot]]:
                reachable_centers.add(center)
                owner = owners.get(center)
                if owner is not None and owner not in slots:
                    slots.add(owner)
                    pending.append(owner)
        bottleneck = (
            f" Bottleneck: {len(slots)} slots across "
            + ", ".join(sorted({endpoints[slot_endpoints[slot]] for slot in slots}))
            + f" can reach only {len(reachable_centers)} distinct centers."
        )
    ordered_owners = sorted(owners.items(), key=lambda item: item[1])
    assignments = "; ".join(
        f"{endpoints[slot_endpoints[slot]]} -> {centers[center]}"
        for center, slot in ordered_owners[:10]
    )
    if len(ordered_owners) > 10:
        assignments += f"; {len(ordered_owners) - 10} more"
    return ElectricalCheck(
        id=check_id,
        status="PASS" if matched == required else "FAIL",
        detail=(
            f"{matched} of {required} endpoint slots can use distinct via centers "
            f"within reviewed endpoint radii. This is geometric allocation only. "
            + (f"Assigned centers: {assignments}." if assignments else "No centers assigned.")
            + (
                " Unfilled endpoints: "
                + ", ".join(sorted({endpoints[slot_endpoints[slot]] for slot in unmatched}))
                + "."
                if unmatched
                else ""
            )
            + bottleneck
        ),
    )
