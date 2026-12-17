"""Measure native return via proximity to each reviewed pad center."""

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def pcb_return_via_proximity(
    prefix: str,
    snapshot: PcbConnectivitySnapshot,
    endpoints: tuple[str, ...],
    vias: list[PcbViaObservation],
    maximum_nm: int,
) -> tuple[ElectricalCheck, ...]:
    """Compare straight-line center distances without inferring routed path length."""
    pads = {pad.pad.casefold(): pad for pad in snapshot.pads}
    checks: list[ElectricalCheck] = []
    for endpoint in endpoints:
        pad = pads.get(endpoint.casefold())
        check_id = f"{prefix}/endpoint-distance/{endpoint}"
        if pad is None or len(pad.positions_nm) != 1 or not vias:
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_RUN",
                    detail="Via proximity requires one physical pad center and matching native vias.",
                )
            )
            continue
        x, y = pad.positions_nm[0]
        distance_squared, via_id = min(
            ((via.x_nm - x) ** 2 + (via.y_nm - y) ** 2, via.id) for via in vias
        )
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if distance_squared <= maximum_nm**2 else "FAIL",
                detail=(
                    f"{endpoint} nearest matching via {via_id} has squared center distance "
                    f"{distance_squared} nm²; reviewed maximum is {maximum_nm} nm."
                ),
            )
        )
    return tuple(checks)
