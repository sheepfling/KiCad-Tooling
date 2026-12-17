"""Exact center spacing for reviewed native return vias."""

from itertools import combinations

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation


def pcb_return_via_spacing(
    prefix: str, vias: list[PcbViaObservation], minimum_nm: int
) -> ElectricalCheck:
    """Compare distinct centers without rounding Euclidean distances."""
    centers = sorted({(via.x_nm, via.y_nm) for via in vias})
    if len(centers) < 2:
        return ElectricalCheck(
            id=f"{prefix}/center-spacing",
            status="NOT_RUN",
            detail="Center spacing requires at least two distinct matching via centers.",
        )
    closest = min(
        ((ax - bx) ** 2 + (ay - by) ** 2, (ax, ay), (bx, by))
        for (ax, ay), (bx, by) in combinations(centers, 2)
    )
    distance_squared, first, second = closest
    return ElectricalCheck(
        id=f"{prefix}/center-spacing",
        status="PASS" if distance_squared >= minimum_nm**2 else "FAIL",
        detail=(
            f"Closest distinct via centers {first} and {second} have squared distance "
            f"{distance_squared} nm²; reviewed minimum is {minimum_nm} nm."
        ),
    )
