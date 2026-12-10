"""Validate simple linear Gerber regions and compare their filled geometry."""

from __future__ import annotations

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
    """A single explicitly closed linear contour in doubled nanometers."""

    layer: str
    layer_index: int
    net: str
    vertices2: tuple[Point2, ...]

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


def point_in_region(point: Point2, region: CopperRegion) -> bool:
    inside = False
    vertices = region.vertices2
    for index, first in enumerate(vertices):
        second = vertices[(index + 1) % len(vertices)]
        if point_segment_within(point, first, second, 0):
            return True
        if (first[1] > point[1]) == (second[1] > point[1]):
            continue
        left = (point[0] - first[0]) * (second[1] - first[1])
        right = (second[0] - first[0]) * (point[1] - first[1])
        if (second[1] > first[1] and left < right) or (second[1] < first[1] and left > right):
            inside = not inside
    return inside


def primitive_touches_region(primitive: CircularCopperPath, region: CopperRegion) -> bool:
    if point_in_region(primitive.start2, region) or point_in_region(primitive.end2, region):
        return True
    return any(
        segments_within(
            primitive.start2,
            primitive.end2,
            region.vertices2[index],
            region.vertices2[(index + 1) % len(region.vertices2)],
            primitive.radius2,
        )
        for index in range(len(region.vertices2))
    )


def regions_touch(first: CopperRegion, second: CopperRegion) -> bool:
    if point_in_region(first.vertices2[0], second) or point_in_region(second.vertices2[0], first):
        return True
    return any(
        segments_intersect(
            first.vertices2[first_index],
            first.vertices2[(first_index + 1) % len(first.vertices2)],
            second.vertices2[second_index],
            second.vertices2[(second_index + 1) % len(second.vertices2)],
        )
        for first_index in range(len(first.vertices2))
        for second_index in range(len(second.vertices2))
    )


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
