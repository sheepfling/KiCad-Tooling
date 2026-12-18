"""Bounded exhaustive geometric allocation after multiple via-center losses."""

from itertools import combinations
from math import comb

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_return_via_allocation import pcb_return_via_allocation
from .pcb_return_via_loss_cut import pcb_return_via_loss_cut

MAX_MULTIPLE_LOSS_SCENARIOS = 4096


def pcb_return_via_multiple_loss(
    prefix: str,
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
    """Require allocation after every loss set of the reviewed size."""
    check_id = f"{prefix}/multiple-loss-endpoint-via-allocation"
    centers = sorted({(via.x_nm, via.y_nm) for via in vias})

    def allocate(remaining: list[PcbViaObservation]) -> ElectricalCheck:
        return pcb_return_via_allocation(
            prefix,
            snapshot,
            endpoints,
            remaining,
            maximum_nm,
            minimum_count,
            count_overrides,
            distance_overrides,
            require_same_net,
        )

    initial = allocate(vias)
    if initial.status != "PASS":
        return ElectricalCheck(
            id=check_id,
            status=initial.status,
            detail=f"Initial allocation is {initial.status}: {initial.detail}",
        )
    if loss_count >= len(centers):
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail=f"Loss of {loss_count} centers can remove all {len(centers)} available centers.",
        )
    scenarios = comb(len(centers), loss_count)
    if scenarios > MAX_MULTIPLE_LOSS_SCENARIOS:
        return pcb_return_via_loss_cut(
            check_id,
            snapshot,
            endpoints,
            vias,
            maximum_nm,
            minimum_count,
            count_overrides,
            distance_overrides,
            require_same_net,
            loss_count,
        )
    for lost in combinations(centers, loss_count):
        removed = set(lost)
        result = allocate([via for via in vias if (via.x_nm, via.y_nm) not in removed])
        if result.status != "PASS":
            return ElectricalCheck(
                id=check_id,
                status=result.status,
                detail=f"Loss of centers {lost} prevents allocation. {result.detail}",
            )
    return ElectricalCheck(
        id=check_id,
        status="PASS",
        detail=f"All {scenarios} loss sets of {loss_count} distinct centers retain a feasible "
        "geometric allocation. Actual current sharing is not established.",
    )
