"""Identify ambiguous diameter comparisons within drill coordinate tolerance."""

from collections import defaultdict

Point = tuple[int, int]
Tool = tuple[int, int]


def ambiguous_drill_diameters(
    expected: dict[Point, int], hits: dict[Point, Tool], tolerance_nm: int
) -> bool:
    """Detect competing nearby matches with different diameter evidence."""
    if tolerance_nm <= 0:
        raise ValueError("Drill coordinate tolerance must be positive")
    cells: dict[Point, list[Point]] = defaultdict(list)
    for hit in hits:
        cells[hit[0] // tolerance_nm, hit[1] // tolerance_nm].append(hit)
    expected_by_hit: dict[Point, list[int]] = defaultdict(list)
    for point, diameter in expected.items():
        cell_x, cell_y = point[0] // tolerance_nm, point[1] // tolerance_nm
        candidates = tuple(
            hit
            for x in range(cell_x - 1, cell_x + 2)
            for y in range(cell_y - 1, cell_y + 2)
            for hit in cells.get((x, y), ())
            if (point[0] - hit[0]) ** 2 + (point[1] - hit[1]) ** 2 <= tolerance_nm**2
        )
        if len({hits[hit] for hit in candidates}) > 1:
            return True
        for hit in candidates:
            expected_by_hit[hit].append(diameter)
    return any(len(set(diameters)) > 1 for diameters in expected_by_hit.values())
