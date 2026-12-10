"""Conservative containment checks for closed enclosure triangle meshes."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Literal, TypeAlias

from .assembly_mesh_surfaces import (
    place_triangle,
    scale_triangle,
    triangle_bounds,
    triangles_intersect,
)
from .assembly_review_models import AssemblyPlacement
from .three_d_glb import Point3, Triangle3

_MAX_SOLID_TRIANGLES = 4_000
_MAX_SELF_INTERSECTION_PAIRS = 2_000_000
_MAX_CONTAINMENT_PAIRS = 2_000_000
_WINDING_TOLERANCE = 0.01

_SolidEdge: TypeAlias = tuple[Point3, Point3]
_SolidEdgeFace: TypeAlias = tuple[int, int]
_SolidEdgeFaces: TypeAlias = Mapping[_SolidEdge, Sequence[_SolidEdgeFace]]
_SolidVertexFaces: TypeAlias = Mapping[Point3, AbstractSet[int]]
_SolidVertexEdges: TypeAlias = Mapping[Point3, AbstractSet[_SolidEdge]]


@dataclass(frozen=True, slots=True)
class SolidContainmentResult:
    """Board relation to one checked, closed enclosure mesh."""

    status: Literal["BOARD_INSIDE_SOLID", "BOARD_OUTSIDE_SOLID"]
    enclosure_components: int
    board_components: int


def _sub(first: Point3, second: Point3) -> Point3:
    return (
        first[0] - second[0],
        first[1] - second[1],
        first[2] - second[2],
    )


def _cross(first: Point3, second: Point3) -> Point3:
    return (
        first[1] * second[2] - first[2] * second[1],
        first[2] * second[0] - first[0] * second[2],
        first[0] * second[1] - first[1] * second[0],
    )


def _dot(first: Point3, second: Point3) -> float:
    return sum(left * right for left, right in zip(first, second, strict=True))


def _edge(first: Point3, second: Point3) -> tuple[_SolidEdge, int]:
    if first == second:
        raise ValueError("Enclosure solid contains a zero-length edge")
    return ((first, second), 1) if first < second else ((second, first), -1)


def _face_components(
    triangles: tuple[Triangle3, ...],
    edge_faces: _SolidEdgeFaces,
) -> tuple[tuple[int, ...], ...]:
    parents = list(range(len(triangles)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(first: int, second: int) -> None:
        left, right = find(first), find(second)
        if left != right:
            parents[max(left, right)] = min(left, right)

    for owners in edge_faces.values():
        if len(owners) != 2:
            raise ValueError("Enclosure mesh is open or non-manifold at an edge")
        (first, first_direction), (second, second_direction) = owners
        if first_direction + second_direction != 0:
            raise ValueError("Enclosure mesh triangles do not have consistent edge orientation")
        union(first, second)
    groups: dict[int, list[int]] = {}
    for index in range(len(triangles)):
        groups.setdefault(find(index), []).append(index)
    return tuple(tuple(items) for items in groups.values())


def _validate_vertex_links(
    vertex_faces: _SolidVertexFaces,
    vertex_edges: _SolidVertexEdges,
    edge_faces: _SolidEdgeFaces,
) -> None:
    for point, faces in vertex_faces.items():
        links: dict[int, list[int]] = {face: [] for face in faces}
        for edge in vertex_edges[point]:
            first, second = (face for face, _ in edge_faces[edge])
            links[first].append(second)
            links[second].append(first)
        if any(len(neighbors) != 2 for neighbors in links.values()):
            raise ValueError("Enclosure mesh is non-manifold at a vertex")
        reached: set[int] = set()
        pending = [next(iter(faces))]
        while pending:
            face = pending.pop()
            if face in reached:
                continue
            reached.add(face)
            pending.extend(links[face])
        if reached != faces:
            raise ValueError("Enclosure mesh has disconnected surface fans at a vertex")


def _bounds_overlap(first: tuple[Point3, Point3], second: tuple[Point3, Point3]) -> bool:
    return all(
        first[0][axis] <= second[1][axis] and second[0][axis] <= first[1][axis] for axis in range(3)
    )


def _validate_self_intersections(triangles: tuple[Triangle3, ...]) -> None:
    bounds = tuple(triangle_bounds(item) for item in triangles)
    order = sorted(range(len(triangles)), key=lambda index: bounds[index][0][0])
    active: list[int] = []
    tested = 0
    for current in order:
        current_min_x = bounds[current][0][0]
        active = [index for index in active if bounds[index][1][0] >= current_min_x]
        for prior in active:
            if not _bounds_overlap(bounds[prior], bounds[current]):
                continue
            if set(triangles[prior]).intersection(triangles[current]):
                continue
            tested += 1
            if tested > _MAX_SELF_INTERSECTION_PAIRS:
                raise ValueError("Enclosure solid self-intersection review exceeds its pair limit")
            if triangles_intersect(triangles[prior], triangles[current]):
                raise ValueError("Enclosure solid has intersecting non-adjacent triangles")
        active.append(current)


def _validate_closed_solid(triangles: tuple[Triangle3, ...]) -> int:
    if not triangles or len(triangles) > _MAX_SOLID_TRIANGLES:
        raise ValueError("Enclosure solid triangle count is outside its supported range")
    edge_faces: dict[_SolidEdge, list[_SolidEdgeFace]] = {}
    vertex_faces: dict[Point3, set[int]] = {}
    vertex_edges: dict[Point3, set[_SolidEdge]] = {}
    for index, triangle in enumerate(triangles):
        if len(set(triangle)) != 3:
            raise ValueError("Enclosure solid has a degenerate triangle")
        first, second, third = triangle
        normal = _cross(_sub(second, first), _sub(third, first))
        if not all(math.isfinite(value) for point in triangle for value in point):
            raise ValueError("Enclosure solid has non-finite coordinates")
        if _dot(normal, normal) < 1e-24:
            raise ValueError("Enclosure solid has a degenerate triangle")
        for point in triangle:
            vertex_faces.setdefault(point, set()).add(index)
        for first_point, second_point in (
            (first, second),
            (second, third),
            (third, first),
        ):
            key, direction = _edge(first_point, second_point)
            edge_faces.setdefault(key, []).append((index, direction))
            vertex_edges.setdefault(first_point, set()).add(key)
            vertex_edges.setdefault(second_point, set()).add(key)
    components = _face_components(triangles, edge_faces)
    _validate_vertex_links(vertex_faces, vertex_edges, edge_faces)
    for component in components:
        origin = triangles[component[0]][0]
        volume = sum(
            _dot(
                _sub(triangles[index][0], origin),
                _cross(
                    _sub(triangles[index][1], origin),
                    _sub(triangles[index][2], origin),
                ),
            )
            / 6.0
            for index in component
        )
        if not math.isfinite(volume) or abs(volume) < 1e-12:
            raise ValueError("Enclosure solid component has no reliable enclosed volume")
    _validate_self_intersections(triangles)
    return len(components)


def _board_component_points(triangles: tuple[Triangle3, ...]) -> tuple[Point3, ...]:
    if not triangles:
        raise ValueError("Board model has no triangles for solid containment review")
    parents = list(range(len(triangles)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(first: int, second: int) -> None:
        left, right = find(first), find(second)
        if left != right:
            parents[max(left, right)] = min(left, right)

    first_face_for_edge: dict[tuple[Point3, Point3], int] = {}
    for index, triangle in enumerate(triangles):
        for first, second in (
            (triangle[0], triangle[1]),
            (triangle[1], triangle[2]),
            (triangle[2], triangle[0]),
        ):
            key, _ = _edge(first, second)
            previous = first_face_for_edge.setdefault(key, index)
            union(index, previous)
    representatives: dict[int, Point3] = {}
    for index, triangle in enumerate(triangles):
        representative: Point3 = (
            sum(point[0] for point in triangle) / 3.0,
            sum(point[1] for point in triangle) / 3.0,
            sum(point[2] for point in triangle) / 3.0,
        )
        representatives.setdefault(find(index), representative)
    return tuple(representatives.values())


def _winding_number(point: Point3, triangles: tuple[Triangle3, ...]) -> float:
    total = 0.0
    for triangle in triangles:
        first, second, third = (_sub(vertex, point) for vertex in triangle)
        lengths = tuple(math.sqrt(_dot(vertex, vertex)) for vertex in (first, second, third))
        if min(lengths) < 1e-12:
            raise ValueError("Board sample lies on the enclosure solid surface")
        numerator = _dot(first, _cross(second, third))
        denominator = (
            lengths[0] * lengths[1] * lengths[2]
            + _dot(first, second) * lengths[2]
            + _dot(second, third) * lengths[0]
            + _dot(third, first) * lengths[1]
        )
        total += 2.0 * math.atan2(numerator, denominator)
    return abs(total) / (4.0 * math.pi)


def assess_solid_containment(
    board: tuple[Triangle3, ...],
    enclosure: tuple[Triangle3, ...],
    *,
    board_unit: Literal["mm", "m"],
    enclosure_unit: Literal["mm", "m"],
    placement: AssemblyPlacement,
) -> SolidContainmentResult:
    """Classify board mesh components against closed enclosure material volume."""
    board_scale = 1000 if board_unit == "m" else 1
    enclosure_scale = 1000 if enclosure_unit == "m" else 1
    board_mm = tuple(scale_triangle(item, board_scale) for item in board)
    enclosure_mm = tuple(place_triangle(item, enclosure_scale, placement) for item in enclosure)
    enclosure_components = _validate_closed_solid(enclosure_mm)
    board_points = _board_component_points(board_mm)
    if len(board_points) * len(enclosure_mm) > _MAX_CONTAINMENT_PAIRS:
        raise ValueError("Solid containment review exceeds its point-triangle pair limit")
    locations = tuple(_winding_number(point, enclosure_mm) for point in board_points)
    inside: list[bool] = []
    for winding in locations:
        if winding <= _WINDING_TOLERANCE:
            inside.append(False)
        elif abs(winding - 1.0) <= _WINDING_TOLERANCE:
            inside.append(True)
        else:
            raise ValueError("Enclosure solid winding number is ambiguous at a board component")
    return SolidContainmentResult(
        status="BOARD_INSIDE_SOLID" if any(inside) else "BOARD_OUTSIDE_SOLID",
        enclosure_components=enclosure_components,
        board_components=len(board_points),
    )
