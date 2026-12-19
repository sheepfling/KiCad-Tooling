"""Deterministic one-to-one matching of quantized drill coordinates."""

from .release_drill_spatial_index import DrillPointIndex, Point


def match_drill_locations(
    expected: dict[Point, int], hits: dict[Point, tuple[int, int]], tolerance_nm: int
) -> tuple[tuple[Point, ...], tuple[Point, ...], tuple[tuple[Point, Point], ...]]:
    """Find a maximum matching using ordered, iterative augmenting paths."""
    index = DrillPointIndex(hits, tolerance_nm)
    candidates = {point: index.nearby(point) for point in expected}
    matched: dict[Point, Point] = {}
    missing: list[Point] = []
    for point in sorted(expected):
        if not _augment(point, candidates, matched):
            missing.append(point)
    return (
        tuple(missing),
        tuple(sorted(hits.keys() - matched.keys())),
        tuple(sorted((point, hit) for hit, point in matched.items())),
    )


def _augment(
    start: Point, candidates: dict[Point, tuple[Point, ...]], matched: dict[Point, Point]
) -> bool:
    visited: set[Point] = set()
    stack = [(start, iter(candidates[start]))]
    path: list[Point] = []
    while stack:
        point, options = stack[-1]
        hit = next(options, None)
        if hit is None:
            stack.pop()
            if path:
                path.pop()
            continue
        if hit in visited:
            continue
        visited.add(hit)
        previous = matched.get(hit)
        if previous is None:
            matched[hit] = point
            for position in range(len(path) - 1, -1, -1):
                matched[path[position]] = stack[position][0]
            return True
        path.append(hit)
        stack.append((previous, iter(candidates[previous])))
    return False
