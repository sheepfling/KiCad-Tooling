"""Bounded coordinate lookup for fabrication drill matching."""

from collections import defaultdict
from collections.abc import Iterable

Point = tuple[int, int]


class DrillPointIndex:
    """Index drill points in tolerance-sized cells."""

    def __init__(self, points: Iterable[Point], tolerance_nm: int) -> None:
        if tolerance_nm <= 0:
            raise ValueError("Drill coordinate tolerance must be positive")
        self.tolerance_nm = tolerance_nm
        self.cells: dict[Point, list[Point]] = defaultdict(list)
        for point in points:
            self.cells[point[0] // tolerance_nm, point[1] // tolerance_nm].append(point)

    def nearby(self, point: Point) -> tuple[Point, ...]:
        """Return candidates ordered by distance and coordinate."""
        tolerance = self.tolerance_nm
        x, y = point[0] // tolerance, point[1] // tolerance
        return tuple(
            sorted(
                (
                    hit
                    for cx in range(x - 1, x + 2)
                    for cy in range(y - 1, y + 2)
                    for hit in self.cells.get((cx, cy), ())
                    if (point[0] - hit[0]) ** 2 + (point[1] - hit[1]) ** 2 <= tolerance**2
                ),
                key=lambda hit: ((point[0] - hit[0]) ** 2 + (point[1] - hit[1]) ** 2, hit),
            )
        )
