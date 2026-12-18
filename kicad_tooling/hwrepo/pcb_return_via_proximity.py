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
    minimum_count: int | None = None,
    eligible_vias: list[PcbViaObservation] | None = None,
    count_overrides: dict[str, int] | None = None,
    distance_overrides: dict[str, int] | None = None,
    require_same_net: bool = False,
) -> tuple[ElectricalCheck, ...]:
    """Compare straight-line center distances without inferring routed path length."""
    pads = {pad.pad.casefold(): pad for pad in snapshot.pads}
    checks: list[ElectricalCheck] = []
    overrides = {key.casefold(): value for key, value in (count_overrides or {}).items()}
    distances = {key.casefold(): value for key, value in (distance_overrides or {}).items()}
    for endpoint in endpoints:
        required_count = overrides.get(endpoint.casefold(), minimum_count)
        radius = distances.get(endpoint.casefold(), maximum_nm)
        pad = pads.get(endpoint.casefold())
        check_id = f"{prefix}/endpoint-distance/{endpoint}"
        count_id = f"{prefix}/endpoint-via-count/{endpoint}"
        center_verified = pad is not None and len(pad.positions_nm) == 1 and pad.physical_count == 1
        if not center_verified or not vias:
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_RUN",
                    detail="Via proximity requires one physical pad center and matching native vias.",
                )
            )
            if required_count is not None:
                checks.append(
                    ElectricalCheck(
                        id=count_id,
                        status="NOT_RUN" if not center_verified else "FAIL",
                        detail="Endpoint via count requires one native pad center and matching vias.",
                    )
                )
            continue
        assert pad is not None
        x, y = pad.positions_nm[0]
        matching = [
            via
            for via in vias
            if not require_same_net or pad.net is not None and via.net == pad.net
        ]
        if not matching:
            checks.append(
                ElectricalCheck(
                    id=check_id, status="FAIL", detail="No matching via on the endpoint net."
                )
            )
            if required_count is not None:
                checks.append(
                    ElectricalCheck(
                        id=count_id, status="FAIL", detail="No matching via on the endpoint net."
                    )
                )
            continue
        if required_count is not None:
            centers = sorted(
                {
                    (via.x_nm, via.y_nm)
                    for via in (matching if eligible_vias is None else eligible_vias)
                    if not require_same_net or via.net == pad.net
                    if (via.x_nm - x) ** 2 + (via.y_nm - y) ** 2 <= radius**2
                }
            )
            checks.append(
                ElectricalCheck(
                    id=count_id,
                    status="PASS" if len(centers) >= required_count else "FAIL",
                    detail=(
                        f"{endpoint} has {len(centers)} distinct matching via centers within "
                        f"{radius} nm; reviewed minimum is {required_count}."
                        + (" Only barrel-eligible vias count." if eligible_vias is not None else "")
                        + (
                            f" First centers (nm): {centers[:10]}."
                            if centers
                            else " No centers in range."
                        )
                    ),
                )
            )
        distance_squared, via_id = min(
            ((via.x_nm - x) ** 2 + (via.y_nm - y) ** 2, via.id) for via in matching
        )
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if distance_squared <= radius**2 else "FAIL",
                detail=(
                    f"{endpoint} nearest matching via {via_id} has squared center distance "
                    f"{distance_squared} nm²; reviewed maximum is {radius} nm."
                ),
            )
        )
    return tuple(checks)
