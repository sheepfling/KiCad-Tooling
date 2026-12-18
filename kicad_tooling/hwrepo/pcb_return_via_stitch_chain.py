"""Check connectivity of a geometric return-via neighbor graph."""

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation


def pcb_return_via_stitch_chain(
    prefix: str, vias: list[PcbViaObservation], maximum_nm: int
) -> ElectricalCheck:
    """Require a path of bounded center hops between all distinct matching centers."""
    centers = sorted({(via.x_nm, via.y_nm) for via in vias})
    check_id = f"{prefix}/stitch-chain"
    if len(centers) < 2:
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Stitch-chain review requires two distinct via centers.",
        )
    remaining = set(centers)
    pending = [centers[0]]
    remaining.remove(centers[0])
    while pending:
        x, y = pending.pop()
        neighbors = {
            (other_x, other_y)
            for other_x, other_y in remaining
            if (x - other_x) ** 2 + (y - other_y) ** 2 <= maximum_nm**2
        }
        remaining.difference_update(neighbors)
        pending.extend(sorted(neighbors))
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if remaining else "PASS",
        detail=(
            f"{len(centers) - len(remaining)} of {len(centers)} distinct via centers are reachable "
            f"from {centers[0]} using hops at most {maximum_nm} nm. "
            + (f"Unreachable center: {min(remaining)}." if remaining else "All centers are linked.")
        ),
    )
