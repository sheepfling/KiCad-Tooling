"""Compare reviewed edge gaps between circular return-via copper lands."""

from itertools import combinations

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation


def pcb_return_via_copper_gap(
    prefix: str, vias: list[PcbViaObservation], minimum_nm: int, *, schema_version: int
) -> ElectricalCheck:
    """Check shared copper layers using exact doubled-radius distances."""
    check_id = f"{prefix}/copper-gap"
    if schema_version < 18 or any(not via.layer_widths for via in vias):
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Via copper gaps require complete native layer-specific widths from schema 18.",
        )
    failures: list[tuple[str, str, str]] = []
    compared = 0
    vias = sorted(vias, key=lambda via: via.id)
    widths = {via.id: {item.layer: item.diameter_nm for item in via.layer_widths} for via in vias}
    for via in vias:
        if via.multiplicity > 1:
            failures.append((via.id, via.id, min(widths[via.id])))
            compared += 1
    for first, second in combinations(vias, 2):
        distance_squared = (first.x_nm - second.x_nm) ** 2 + (first.y_nm - second.y_nm) ** 2
        for layer in sorted(widths[first.id].keys() & widths[second.id].keys()):
            compared += 1
            doubled_required = widths[first.id][layer] + widths[second.id][layer] + 2 * minimum_nm
            if 4 * distance_squared < doubled_required**2:
                failures.append((first.id, second.id, layer))
    if not compared:
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Via copper gaps require two matching vias sharing a native copper layer.",
        )
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if failures else "PASS",
        detail=(
            f"Compared {compared} shared-layer via pairs against {minimum_nm} nm minimum copper gap. "
            + (
                f"First failing pair and layer: {failures[0]}."
                if failures
                else "All gaps meet the bound."
            )
        ),
    )
