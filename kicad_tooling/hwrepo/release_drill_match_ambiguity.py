"""Identify ambiguous diameter comparisons within drill coordinate tolerance."""

from collections import defaultdict

from .release_drill_spatial_index import DrillPointIndex

Point = tuple[int, int]
Tool = tuple[int, int]


def ambiguous_drill_diameters(
    expected: dict[Point, int], hits: dict[Point, Tool], tolerance_nm: int
) -> bool:
    """Detect competing nearby matches with different diameter evidence."""
    index = DrillPointIndex(hits, tolerance_nm)
    expected_by_hit: dict[Point, list[int]] = defaultdict(list)
    for point, diameter in expected.items():
        candidates = index.nearby(point)
        if len({hits[hit] for hit in candidates}) > 1:
            return True
        for hit in candidates:
            expected_by_hit[hit].append(diameter)
    return any(len(set(diameters)) > 1 for diameters in expected_by_hit.values())
