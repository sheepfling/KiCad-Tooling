"""Screen distinct endpoint allocation after loss of one physical via center."""

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_return_via_allocation import pcb_return_via_allocation


def pcb_return_via_allocation_survival(
    prefix: str,
    snapshot: PcbConnectivitySnapshot,
    endpoints: tuple[str, ...],
    vias: list[PcbViaObservation],
    maximum_nm: int,
    minimum_count: int,
    count_overrides: dict[str, int],
    distance_overrides: dict[str, int],
    require_same_net: bool,
) -> ElectricalCheck:
    """Require a feasible distinct allocation after removal of each center."""
    check_id = f"{prefix}/single-loss-endpoint-via-allocation"
    centers = sorted({(via.x_nm, via.y_nm) for via in vias})
    initial = pcb_return_via_allocation(
        prefix,
        snapshot,
        endpoints,
        vias,
        maximum_nm,
        minimum_count,
        count_overrides,
        distance_overrides,
        require_same_net,
    )
    if initial.status != "PASS":
        return ElectricalCheck(
            id=check_id,
            status=initial.status,
            detail=f"Initial allocation is {initial.status}: {initial.detail}",
        )
    for center in centers:
        remaining = [via for via in vias if (via.x_nm, via.y_nm) != center]
        result = pcb_return_via_allocation(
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
        if result.status != "PASS":
            return ElectricalCheck(
                id=check_id,
                status=result.status,
                detail=f"Loss of center {center} prevents allocation. {result.detail}",
            )
    return ElectricalCheck(
        id=check_id,
        status="PASS",
        detail=f"All {len(centers)} single-center removals retain a feasible geometric allocation. "
        "Actual current sharing is not established.",
    )
