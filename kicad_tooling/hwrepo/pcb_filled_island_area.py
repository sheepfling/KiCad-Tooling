"""Integer area of native filled copper contours."""

from .pcb_connectivity_observations import PcbZoneFilledIslandObservation


def _ring_area_twice_nm2(ring: tuple[tuple[int, int], ...]) -> int:
    return sum(
        point[0] * ring[(index + 1) % len(ring)][1] - ring[(index + 1) % len(ring)][0] * point[1]
        for index, point in enumerate(ring)
    )


def filled_island_area_twice_nm2(island: PcbZoneFilledIslandObservation) -> int | None:
    """Subtract hole areas from the outer contour using exact integer arithmetic."""
    area = abs(_ring_area_twice_nm2(island.outline_nm)) - sum(
        abs(_ring_area_twice_nm2(hole)) for hole in island.holes_nm
    )
    return area if area > 0 else None
