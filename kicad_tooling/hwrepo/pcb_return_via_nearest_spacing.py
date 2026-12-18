"""Screen nearest-neighbor spacing of distinct reviewed return-via centers."""

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbViaObservation


def pcb_return_via_nearest_spacing(
    prefix: str, vias: list[PcbViaObservation], maximum_nm: int
) -> ElectricalCheck:
    """Require every distinct center to have another center within the bound."""
    centers = sorted({(via.x_nm, via.y_nm) for via in vias})
    if len(centers) < 2:
        return ElectricalCheck(
            id=f"{prefix}/nearest-center-spacing",
            status="NOT_RUN",
            detail="Nearest-center spacing requires at least two distinct matching via centers.",
        )
    distances = tuple(
        (
            min(
                (x - other_x) ** 2 + (y - other_y) ** 2
                for other_x, other_y in centers
                if (other_x, other_y) != (x, y)
            ),
            (x, y),
        )
        for x, y in centers
    )
    worst, center = max(distances)
    return ElectricalCheck(
        id=f"{prefix}/nearest-center-spacing",
        status="PASS" if worst <= maximum_nm**2 else "FAIL",
        detail=(
            f"Via center {center} has nearest-neighbor squared distance {worst} nm²; "
            f"reviewed maximum is {maximum_nm} nm."
        ),
    )
