"""Screen stitch hops using shared native copper layers."""

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation


def pcb_return_via_layer_chain(
    prefix: str, vias: list[PcbViaObservation], maximum_nm: int, *, schema_version: int
) -> ElectricalCheck:
    """Require a connected graph of nearby vias sharing at least one copper layer."""
    check_id = f"{prefix}/shared-layer-stitch-chain"
    if schema_version < 18 or any(not via.layer_widths for via in vias):
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Shared-layer stitch hops require schema 18 native layer widths.",
        )
    if len({(via.x_nm, via.y_nm) for via in vias}) < 2:
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Shared-layer stitch hops require two distinct via centers.",
        )
    ordered = sorted(vias, key=lambda via: via.id)
    layers = [{width.layer for width in via.layer_widths} for via in ordered]
    remaining = set(range(1, len(ordered)))
    pending = [0]
    while pending:
        index = pending.pop()
        via = ordered[index]
        neighbors = {
            other
            for other in remaining
            if layers[index] & layers[other]
            and (via.x_nm - ordered[other].x_nm) ** 2 + (via.y_nm - ordered[other].y_nm) ** 2
            <= maximum_nm**2
        }
        remaining.difference_update(neighbors)
        pending.extend(sorted(neighbors))
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if remaining else "PASS",
        detail=(
            f"{len(ordered) - len(remaining)} of {len(ordered)} matching vias are reachable "
            f"from {ordered[0].id} within {maximum_nm} nm hops on shared copper layers. "
            + (
                f"First unreachable via: {ordered[min(remaining)].id}."
                if remaining
                else "All linked."
            )
        ),
    )
