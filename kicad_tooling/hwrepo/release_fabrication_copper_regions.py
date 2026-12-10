"""Validate simple linear Gerber regions with bounded cut-in holes."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

Point2 = tuple[int, int]
_MAX_REGION_VERTICES = 512


class GerberInputError(ValueError):
    """Gerber content is outside the bounded fabrication review profile."""


@dataclass(frozen=True, slots=True)
class CopperRegion:
    """A bounded linear copper region with an optional cut-in hole."""

    layer: str
    layer_index: int
    net: str
    vertices2: tuple[Point2, ...]
    holes2: tuple[tuple[Point2, ...], ...] = ()

    @property
    def is_pad_flash(self) -> bool:
        return False


class CircularCopperPath(Protocol):
    @property
    def start2(self) -> Point2: ...

    @property
    def end2(self) -> Point2: ...

    @property
    def radius2(self) -> int: ...


def validate_region_vertices(
    coordinates: Sequence[Point2], path: Path, line_number: int
) -> tuple[Point2, ...]:
    """Validate and normalize one closed, simple linear region contour."""
    if len(coordinates) < 4 or coordinates[0] != coordinates[-1]:
        raise GerberInputError(
            f"{path.name}:{line_number} region is empty or does not close explicitly"
        )
    vertices = tuple(coordinates[:-1])
    if len(vertices) > _MAX_REGION_VERTICES:
        raise GerberInputError(
            f"{path.name}:{line_number} region exceeds {_MAX_REGION_VERTICES} vertices"
        )
    if len(vertices) < 3 or len(set(vertices)) != len(vertices):
        raise GerberInputError(f"{path.name}:{line_number} region repeats a vertex")
    if any(
        vertices[index] == vertices[(index + 1) % len(vertices)] for index in range(len(vertices))
    ):
        raise GerberInputError(f"{path.name}:{line_number} region has a zero-length edge")
    area2 = sum(
        vertices[index][0] * vertices[(index + 1) % len(vertices)][1]
        - vertices[(index + 1) % len(vertices)][0] * vertices[index][1]
        for index in range(len(vertices))
    )
    if area2 == 0:
        raise GerberInputError(f"{path.name}:{line_number} region has zero area")
    for first_index in range(len(vertices)):
        first_start = vertices[first_index]
        first_end = vertices[(first_index + 1) % len(vertices)]
        for second_index in range(first_index + 1, len(vertices)):
            if second_index == first_index + 1 or (
                first_index == 0 and second_index == len(vertices) - 1
            ):
                continue
            second_start = vertices[second_index]
            second_end = vertices[(second_index + 1) % len(vertices)]
            if segments_intersect(first_start, first_end, second_start, second_end):
                raise GerberInputError(f"{path.name}:{line_number} region is self-intersecting")
    return vertices


def validate_region_contours(
    coordinates: Sequence[Point2], path: Path, line_number: int
) -> tuple[tuple[Point2, ...], tuple[tuple[Point2, ...], ...]]:
    """Validate a simple linear region or one axis-aligned linear cut-in hole."""
    if len(coordinates) < 4 or coordinates[0] != coordinates[-1]:
        return validate_region_vertices(coordinates, path, line_number), ()
    vertices = tuple(coordinates[:-1])
    if len(vertices) > _MAX_REGION_VERTICES:
        raise GerberInputError(
            f"{path.name}:{line_number} region exceeds {_MAX_REGION_VERTICES} vertices"
        )
    repeated = {point for point, count in Counter(vertices).items() if count > 1}
    if not repeated:
        return validate_region_vertices(coordinates, path, line_number), ()
    if len(repeated) != 2 or any(Counter(vertices)[point] != 2 for point in repeated):
        raise GerberInputError(
            f"{path.name}:{line_number} region has unsupported repeated contour vertices"
        )

    first_endpoint, second_endpoint = tuple(repeated)
    if first_endpoint == second_endpoint or not (
        first_endpoint[0] == second_endpoint[0] or first_endpoint[1] == second_endpoint[1]
    ):
        raise GerberInputError(
            f"{path.name}:{line_number} region cut-in is not horizontal or vertical"
        )

    edges = tuple(
        (vertices[index], vertices[(index + 1) % len(vertices)]) for index in range(len(vertices))
    )
    reverse_pairs = tuple(
        (first_index, second_index)
        for first_index, (start, end) in enumerate(edges)
        for second_index in range(first_index + 2, len(edges))
        if start == edges[second_index][1] and end == edges[second_index][0]
    )
    if len(reverse_pairs) != 1:
        raise GerberInputError(
            f"{path.name}:{line_number} region does not have one unambiguous cut-in"
        )

    first_index, second_index = reverse_pairs[0]
    for reverse_index in (first_index, second_index):
        start_index = (reverse_index + 1) % len(vertices)
        rotated = vertices[start_index:] + vertices[:start_index]
        forward_index = next(
            (
                index
                for index in range(len(rotated) - 1)
                if rotated[index] == rotated[0] and rotated[index + 1] == rotated[-1]
            ),
            None,
        )
        if forward_index is None or forward_index < 2:
            continue
        if rotated[-1] != rotated[forward_index + 1]:
            continue
        outer_coordinates = rotated[: forward_index + 1]
        hole_coordinates = rotated[forward_index + 1 :]
        try:
            outer = validate_region_vertices(outer_coordinates, path, line_number)
            hole = validate_region_vertices(hole_coordinates, path, line_number)
        except GerberInputError:
            continue
        if _signed_area(outer) * _signed_area(hole) >= 0:
            continue
        cut_start, cut_end = rotated[0], rotated[forward_index + 1]
        if not _cut_in_bounds(outer, hole, cut_start, cut_end):
            continue
        return outer, (hole,)

    raise GerberInputError(
        f"{path.name}:{line_number} region cut-in is outside the supported linear profile"
    )


def point_in_region(point: Point2, region: CopperRegion) -> bool:
    inside, on_boundary = _point_in_contour(point, region.vertices2)
    if on_boundary:
        return True
    if not inside:
        return False
    return not any(
        hole_inside or hole_boundary
        for hole_inside, hole_boundary in (_point_in_contour(point, hole) for hole in region.holes2)
    )


def primitive_touches_region(primitive: CircularCopperPath, region: CopperRegion) -> bool:
    if point_in_region(primitive.start2, region) or point_in_region(primitive.end2, region):
        return True
    return any(
        segments_within(
            primitive.start2,
            primitive.end2,
            start,
            end,
            primitive.radius2,
        )
        for contour in (region.vertices2, *region.holes2)
        for start, end in _contour_edges(contour)
    )


def regions_touch(first: CopperRegion, second: CopperRegion) -> bool:
    if point_in_region(first.vertices2[0], second) or point_in_region(second.vertices2[0], first):
        return True
    return any(
        segments_intersect(first_start, first_end, second_start, second_end)
        for first_contour in (first.vertices2, *first.holes2)
        for first_start, first_end in _contour_edges(first_contour)
        for second_contour in (second.vertices2, *second.holes2)
        for second_start, second_end in _contour_edges(second_contour)
    )


def _point_in_contour(point: Point2, vertices: Sequence[Point2]) -> tuple[bool, bool]:
    inside = False
    for index, first in enumerate(vertices):
        second = vertices[(index + 1) % len(vertices)]
        if point_segment_within(point, first, second, 0):
            return True, True
        if (first[1] > point[1]) == (second[1] > point[1]):
            continue
        left = (point[0] - first[0]) * (second[1] - first[1])
        right = (second[0] - first[0]) * (point[1] - first[1])
        if (second[1] > first[1] and left < right) or (second[1] < first[1] and left > right):
            inside = not inside
    return inside, False


def _contour_edges(vertices: Sequence[Point2]) -> tuple[tuple[Point2, Point2], ...]:
    return tuple(
        (vertices[index], vertices[(index + 1) % len(vertices)]) for index in range(len(vertices))
    )


def _signed_area(vertices: Sequence[Point2]) -> int:
    return sum(
        vertices[index][0] * vertices[(index + 1) % len(vertices)][1]
        - vertices[(index + 1) % len(vertices)][0] * vertices[index][1]
        for index in range(len(vertices))
    )


def _cut_in_bounds(
    outer: tuple[Point2, ...],
    hole: tuple[Point2, ...],
    cut_start: Point2,
    cut_end: Point2,
) -> bool:
    inside, boundary = _point_in_contour(hole[0], outer)
    if not inside or boundary:
        return False
    if any(
        segments_intersect(outer_start, outer_end, hole_start, hole_end)
        for outer_start, outer_end in _contour_edges(outer)
        for hole_start, hole_end in _contour_edges(hole)
    ):
        return False
    return _cut_in_touches_only_at_vertex(outer, cut_start, cut_end) and (
        _cut_in_touches_only_at_vertex(hole, cut_end, cut_start)
    )


def _cut_in_touches_only_at_vertex(
    contour: tuple[Point2, ...], shared: Point2, other: Point2
) -> bool:
    for start, end in _contour_edges(contour):
        if not segments_intersect(shared, other, start, end):
            continue
        if shared not in (start, end):
            return False
        endpoint = end if start == shared else start
        if point_segment_within(endpoint, shared, other, 0):
            return False
    return True


def point_segment_within(point: Point2, start: Point2, end: Point2, radius: int) -> bool:
    vx, vy = end[0] - start[0], end[1] - start[1]
    wx, wy = point[0] - start[0], point[1] - start[1]
    length_squared = vx * vx + vy * vy
    radius_squared = radius * radius
    if length_squared == 0:
        return wx * wx + wy * wy <= radius_squared
    projection = wx * vx + wy * vy
    if projection <= 0:
        return wx * wx + wy * wy <= radius_squared
    if projection >= length_squared:
        dx, dy = point[0] - end[0], point[1] - end[1]
        return dx * dx + dy * dy <= radius_squared
    cross = vx * wy - vy * wx
    return cross * cross <= radius_squared * length_squared


def segments_within(a: Point2, b: Point2, c: Point2, d: Point2, radius2: int) -> bool:
    if segments_intersect(a, b, c, d):
        return True
    return any(
        point_segment_within(point, start, end, radius2)
        for point, start, end in ((a, c, d), (b, c, d), (c, a, b), (d, a, b))
    )


def segments_intersect(a: Point2, b: Point2, c: Point2, d: Point2) -> bool:
    o1, o2 = orientation(a, b, c), orientation(a, b, d)
    o3, o4 = orientation(c, d, a), orientation(c, d, b)
    if o1 == 0 and on_segment(a, b, c):
        return True
    if o2 == 0 and on_segment(a, b, d):
        return True
    if o3 == 0 and on_segment(c, d, a):
        return True
    if o4 == 0 and on_segment(c, d, b):
        return True
    first_crosses = (o1 > 0 and o2 < 0) or (o1 < 0 and o2 > 0)
    second_crosses = (o3 > 0 and o4 < 0) or (o3 < 0 and o4 > 0)
    return first_crosses and second_crosses


def orientation(a: Point2, b: Point2, c: Point2) -> int:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def on_segment(a: Point2, b: Point2, point: Point2) -> bool:
    return min(a[0], b[0]) <= point[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= point[1] <= max(
        a[1], b[1]
    )
