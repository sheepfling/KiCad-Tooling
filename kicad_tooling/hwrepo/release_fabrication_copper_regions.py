"""Validate bounded linear and curved Gerber regions with cut-in holes."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from .release_fabrication_copper_region_uncertainty import validate_arc_chord_separation

Point2 = tuple[int, int]
MAX_REGION_VERTICES = 512


class GerberInputError(ValueError):
    """Gerber content is outside the bounded fabrication review profile."""


@dataclass(frozen=True, slots=True)
class CopperRegion:
    """A bounded copper region with optional cut-in holes and contour error."""

    layer: str
    layer_index: int
    net: str
    vertices2: tuple[Point2, ...]
    holes2: tuple[tuple[Point2, ...], ...] = ()
    boundary_error2: int = 0
    is_pad_flash: bool = False
    pad_flash_shape: Literal["rectangle", "obround", "roundrect"] | None = None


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
    if len(vertices) > MAX_REGION_VERTICES:
        raise GerberInputError(
            f"{path.name}:{line_number} region exceeds {MAX_REGION_VERTICES} vertices"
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
    coordinates: Sequence[Point2],
    path: Path,
    line_number: int,
    *,
    arc_edges: Sequence[tuple[Point2, Point2]] = (),
    boundary_error2: int = 0,
) -> tuple[tuple[Point2, ...], tuple[tuple[Point2, ...], ...]]:
    """Validate bounded region contours with axis-aligned cut-in holes."""
    if len(coordinates) < 4 or coordinates[0] != coordinates[-1]:
        return validate_region_vertices(coordinates, path, line_number), ()
    vertices = tuple(coordinates[:-1])
    if len(vertices) > MAX_REGION_VERTICES:
        raise GerberInputError(
            f"{path.name}:{line_number} region exceeds {MAX_REGION_VERTICES} vertices"
        )
    vertex_counts = Counter(vertices)
    repeated = {point for point, count in vertex_counts.items() if count > 1}
    if not repeated:
        outer = validate_region_vertices(coordinates, path, line_number)
        _validate_arc_topology((outer,), arc_edges, (), boundary_error2, path, line_number)
        return outer, ()
    if any(vertex_counts[point] != 2 for point in repeated):
        raise GerberInputError(
            f"{path.name}:{line_number} region has unsupported repeated contour vertices"
        )
    edges = _contour_edges(vertices)
    reverse_pairs = _reverse_edge_pairs(edges)
    paired_edges = {index for pair in reverse_pairs for index in pair}
    cut_endpoints = {point for pair in reverse_pairs for index in pair for point in edges[index]}
    if (
        not reverse_pairs
        or len(paired_edges) != len(reverse_pairs) * 2
        or cut_endpoints != repeated
        or len(cut_endpoints) != len(reverse_pairs) * 2
    ):
        raise GerberInputError(
            f"{path.name}:{line_number} region does not have unambiguous cut-ins"
        )
    if any(
        edges[first][0][0] != edges[first][1][0] and edges[first][0][1] != edges[first][1][1]
        for first, _second in reverse_pairs
    ):
        raise GerberInputError(
            f"{path.name}:{line_number} region cut-in is not horizontal or vertical"
        )
    boundary_edges = tuple(edge for index, edge in enumerate(edges) if index not in paired_edges)
    rings = _rings_from_edges(boundary_edges, path, line_number)
    if len(rings) != len(reverse_pairs) + 1:
        raise GerberInputError(
            f"{path.name}:{line_number} region cut-ins do not identify separate hole contours"
        )
    outer_index = _outer_ring_index(rings)
    if outer_index is None:
        raise GerberInputError(
            f"{path.name}:{line_number} region has no unique contour containing every hole"
        )
    outer = rings[outer_index]
    holes = tuple(ring for index, ring in enumerate(rings) if index != outer_index)
    if any(_signed_area(outer) * _signed_area(hole) >= 0 for hole in holes):
        raise GerberInputError(
            f"{path.name}:{line_number} hole winding differs from its outer ring"
        )
    if not _holes_are_disjoint(holes):
        raise GerberInputError(f"{path.name}:{line_number} hole contours overlap or nest")
    if not _cut_ins_connect_contours(outer, holes, reverse_pairs, edges):
        raise GerberInputError(
            f"{path.name}:{line_number} region cut-ins are outside the supported linear profile"
        )
    _validate_arc_topology(
        (outer, *holes),
        arc_edges,
        tuple(edges[first] for first, _second in reverse_pairs),
        boundary_error2,
        path,
        line_number,
    )
    return outer, tuple(sorted(holes, key=lambda ring: ring[0]))


def _validate_arc_topology(
    contours: Sequence[Sequence[Point2]],
    arc_edges: Sequence[tuple[Point2, Point2]],
    cut_edges: Sequence[tuple[Point2, Point2]],
    boundary_error2: int,
    path: Path,
    line_number: int,
) -> None:
    if not arc_edges:
        if boundary_error2:
            raise GerberInputError(
                f"{path.name}:{line_number} region has arc error without curved edges"
            )
        return
    try:
        validate_arc_chord_separation(
            contours,
            arc_edges,
            cut_edges,
            boundary_error2,
            segment_within=segments_within,
        )
    except ValueError as error:
        raise GerberInputError(f"{path.name}:{line_number} {error}") from error


def _reverse_edge_pairs(
    edges: Sequence[tuple[Point2, Point2]],
) -> tuple[tuple[int, int], ...]:
    return tuple(
        (first_index, second_index)
        for first_index, (start, end) in enumerate(edges)
        for second_index in range(first_index + 2, len(edges))
        if not (first_index == 0 and second_index == len(edges) - 1)
        and start == edges[second_index][1]
        and end == edges[second_index][0]
    )


def _rings_from_edges(
    edges: Sequence[tuple[Point2, Point2]], path: Path, line_number: int
) -> tuple[tuple[Point2, ...], ...]:
    outgoing: dict[Point2, Point2] = {}
    incoming: dict[Point2, Point2] = {}
    for start, end in edges:
        if start in outgoing or end in incoming:
            raise GerberInputError(f"{path.name}:{line_number} region contours touch or branch")
        outgoing[start] = end
        incoming[end] = start
    if set(outgoing) != set(incoming):
        raise GerberInputError(f"{path.name}:{line_number} region has open cut contours")

    unvisited = set(outgoing)
    rings: list[tuple[Point2, ...]] = []
    while unvisited:
        start = min(unvisited)
        current = start
        contour: list[Point2] = []
        while current in unvisited:
            unvisited.remove(current)
            contour.append(current)
            current = outgoing[current]
        if current != start:
            raise GerberInputError(f"{path.name}:{line_number} region contours merge")
        rings.append(validate_region_vertices((*contour, start), path, line_number))
    return tuple(rings)


def _outer_ring_index(rings: Sequence[tuple[Point2, ...]]) -> int | None:
    candidates = tuple(
        index
        for index, outer in enumerate(rings)
        if all(
            index == inner_index or _contour_strictly_contains(outer, inner)
            for inner_index, inner in enumerate(rings)
        )
    )
    return candidates[0] if len(candidates) == 1 else None


def _contour_strictly_contains(outer: tuple[Point2, ...], inner: tuple[Point2, ...]) -> bool:
    inside, boundary = _point_in_contour(inner[0], outer)
    if not inside or boundary:
        return False
    return not any(
        segments_intersect(outer_start, outer_end, inner_start, inner_end)
        for outer_start, outer_end in _contour_edges(outer)
        for inner_start, inner_end in _contour_edges(inner)
    )


def _holes_are_disjoint(holes: Sequence[tuple[Point2, ...]]) -> bool:
    return all(
        not _point_in_contour(first[0], second)[0]
        and not _point_in_contour(second[0], first)[0]
        and not any(
            segments_intersect(first_start, first_end, second_start, second_end)
            for first_start, first_end in _contour_edges(first)
            for second_start, second_end in _contour_edges(second)
        )
        for first_index, first in enumerate(holes)
        for second in holes[first_index + 1 :]
    )


def _cut_ins_connect_contours(
    outer: tuple[Point2, ...],
    holes: Sequence[tuple[Point2, ...]],
    reverse_pairs: Sequence[tuple[int, int]],
    edges: Sequence[tuple[Point2, Point2]],
) -> bool:
    ring_by_index = (outer, *holes)
    connections: dict[int, set[int]] = {index: set() for index in range(len(ring_by_index))}
    connected_cut_points: set[tuple[int, Point2]] = set()
    connected_ring_pairs: set[frozenset[int]] = set()
    cuts: list[tuple[Point2, Point2]] = []
    for first_index, _second_index in reverse_pairs:
        start, end = edges[first_index]
        if start == end or not (start[0] == end[0] or start[1] == end[1]):
            return False
        start_rings = _rings_containing_boundary_point(start, ring_by_index)
        end_rings = _rings_containing_boundary_point(end, ring_by_index)
        if len(start_rings) != 1 or len(end_rings) != 1 or start_rings == end_rings:
            return False
        first_ring, second_ring = start_rings[0], end_rings[0]
        ring_pair = frozenset((first_ring, second_ring))
        if ring_pair in connected_ring_pairs or any(
            endpoint in connected_cut_points
            for endpoint in ((first_ring, start), (second_ring, end))
        ):
            return False
        if not _cut_in_touches_only_at_vertex(ring_by_index[first_ring], start, end):
            return False
        if not _cut_in_touches_only_at_vertex(ring_by_index[second_ring], end, start):
            return False
        for other_index, ring in enumerate(ring_by_index):
            if other_index in (first_ring, second_ring):
                continue
            if any(
                segments_intersect(start, end, ring_start, ring_end)
                for ring_start, ring_end in _contour_edges(ring)
            ):
                return False
        connected_ring_pairs.add(ring_pair)
        connected_cut_points.update(((first_ring, start), (second_ring, end)))
        connections[first_ring].add(second_ring)
        connections[second_ring].add(first_ring)
        cuts.append((start, end))
    if len(connected_ring_pairs) != len(ring_by_index) - 1:
        return False
    visited = {0}
    pending = [0]
    while pending:
        for neighbor in connections[pending.pop()]:
            if neighbor not in visited:
                visited.add(neighbor)
                pending.append(neighbor)
    return len(visited) == len(ring_by_index) and not any(
        segments_intersect(*first, *second)
        for first_index, first in enumerate(cuts)
        for second in cuts[first_index + 1 :]
    )


def _rings_containing_boundary_point(
    point: Point2, rings: Sequence[tuple[Point2, ...]]
) -> tuple[int, ...]:
    return tuple(index for index, ring in enumerate(rings) if _point_in_contour(point, ring)[1])


def point_in_region(point: Point2, region: CopperRegion) -> bool | None:
    if region.boundary_error2 and any(
        point_segment_within(point, start, end, region.boundary_error2)
        for contour in (region.vertices2, *region.holes2)
        for start, end in _contour_edges(contour)
    ):
        return None
    inside, on_boundary = _point_in_contour(point, region.vertices2)
    if on_boundary:
        return True
    if not inside:
        return False
    return not any(
        hole_inside or hole_boundary
        for hole_inside, hole_boundary in (_point_in_contour(point, hole) for hole in region.holes2)
    )


def primitive_touches_region(primitive: CircularCopperPath, region: CopperRegion) -> bool | None:
    start_membership = point_in_region(primitive.start2, region)
    end_membership = point_in_region(primitive.end2, region)
    if start_membership is True or end_membership is True:
        return True
    possible_radius = primitive.radius2 + region.boundary_error2
    possible_contact = any(
        segments_within(
            primitive.start2,
            primitive.end2,
            start,
            end,
            possible_radius,
        )
        for contour in (region.vertices2, *region.holes2)
        for start, end in _contour_edges(contour)
    )
    if region.boundary_error2:
        return None if possible_contact or None in (start_membership, end_membership) else False
    return possible_contact


def regions_touch(first: CopperRegion, second: CopperRegion) -> bool | None:
    first_membership = point_in_region(first.vertices2[0], second)
    second_membership = point_in_region(second.vertices2[0], first)
    if first_membership is True or second_membership is True:
        return True
    boundary_error = first.boundary_error2 + second.boundary_error2
    possible_contact = any(
        segments_within(first_start, first_end, second_start, second_end, boundary_error)
        for first_contour in (first.vertices2, *first.holes2)
        for first_start, first_end in _contour_edges(first_contour)
        for second_contour in (second.vertices2, *second.holes2)
        for second_start, second_end in _contour_edges(second_contour)
    )
    if boundary_error:
        return None if possible_contact or None in (first_membership, second_membership) else False
    return possible_contact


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
