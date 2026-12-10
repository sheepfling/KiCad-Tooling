"""Bounded geometry evaluation for Gerber copper region contours."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from importlib import import_module
from itertools import pairwise
from typing import Protocol, cast

from .pcb_gerber_x2_arc_geometry import circular_arc_points
from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_geometry_types import GerberX2Geometry as _Geometry

MAX_REGION_ARC_SAGITTA_MM = 1e-5
MAX_REGION_CONTOUR_SEGMENTS = 100_000
MAX_REGION_CUT_INS = 1_024
ROUND_QUADRANT_SEGMENTS = 128

_Point = tuple[float, float]
_Arc = tuple[bool | None, tuple[float | None, float | None]]
_ArcSegment = tuple[_Point, _Point, _Arc]


class _RegionGeometry(_Geometry, Protocol):
    boundary: _RegionGeometry

    def buffer(self, distance: float, **kwargs: object) -> _RegionGeometry: ...

    def contains(self, other: _RegionGeometry) -> bool: ...

    def difference(self, other: _Geometry) -> _RegionGeometry: ...

    def intersects(self, other: _RegionGeometry) -> bool: ...


class _ArcPolyPrimitive(Protocol):
    segments: Iterable[_ArcSegment]


@dataclass(frozen=True, slots=True)
class _RingGeometry:
    nominal: _RegionGeometry
    definite: _RegionGeometry
    outer: _RegionGeometry
    tessellation_segments: int
    orientation: int
    approximate: bool


def _signed_area(coordinates: list[_Point]) -> float:
    return sum(start[0] * end[1] - end[0] * start[1] for start, end in pairwise(coordinates)) / 2


def _ring_geometry(segments: tuple[_ArcSegment, ...]) -> _RingGeometry:
    coordinates: list[_Point] = []
    maximum_error = 0.0
    segment_count = 0
    for start, end, arc in segments:
        if not all(math.isfinite(value) for value in (*start, *end)):
            raise IncompleteGerberEvidence("Gerber region has non-finite coordinates")
        if not coordinates:
            coordinates.append(start)
        elif coordinates[-1] != start:
            raise IncompleteGerberEvidence("Gerber region contour segments are disconnected")
        clockwise, center = arc
        if clockwise is None:
            coordinates.append(end)
        else:
            center_x, center_y = center
            if center_x is None or center_y is None:
                raise IncompleteGerberEvidence("Gerber region arc has no center")
            radius = math.hypot(start[0] - center_x, start[1] - center_y)
            points, error, count = circular_arc_points(
                start,
                end,
                (center_x, center_y),
                clockwise,
                maximum_sagitta=min(radius * 1e-5, MAX_REGION_ARC_SAGITTA_MM),
            )
            segment_count += count
            if segment_count > MAX_REGION_CONTOUR_SEGMENTS:
                raise IncompleteGerberEvidence(
                    "Gerber region exceeds the supported contour-tessellation budget"
                )
            maximum_error = max(maximum_error, error)
            coordinates.extend(points[1:])
        if len(coordinates) > MAX_REGION_CONTOUR_SEGMENTS:
            raise IncompleteGerberEvidence("Gerber region contour exceeds its point limit")

    if len(coordinates) < 4 or coordinates[0] != coordinates[-1]:
        raise IncompleteGerberEvidence("Gerber region contour is not explicitly closed")
    signed_area = _signed_area(coordinates)
    if signed_area == 0:
        raise IncompleteGerberEvidence("Gerber region contour has no orientation")

    polygon = cast(_RegionGeometry, import_module("shapely.geometry").Polygon(coordinates))
    if polygon.is_empty or not polygon.is_valid or polygon.area <= 0:
        raise IncompleteGerberEvidence("Gerber region outline is empty or invalid")
    orientation = 1 if signed_area > 0 else -1
    if maximum_error == 0:
        return _RingGeometry(polygon, polygon, polygon, 0, orientation, False)

    definite = polygon.buffer(-maximum_error, join_style="mitre")
    outer_radius = maximum_error / math.cos(math.pi / (4 * ROUND_QUADRANT_SEGMENTS))
    outer = polygon.buffer(
        outer_radius,
        join_style="round",
        quad_segs=ROUND_QUADRANT_SEGMENTS,
    )
    if definite.is_empty or not definite.is_valid or outer.is_empty or not outer.is_valid:
        raise IncompleteGerberEvidence("Gerber curved-region bounds are invalid or indeterminate")
    return _RingGeometry(polygon, definite, outer, segment_count, orientation, True)


def _cut_in_pairs(segments: tuple[_ArcSegment, ...]) -> tuple[tuple[int, int], ...]:
    directed_lines: dict[tuple[_Point, _Point], list[int]] = {}
    for index, (start, end, (clockwise, _)) in enumerate(segments):
        if clockwise is None:
            if start == end:
                raise IncompleteGerberEvidence("Gerber region has a zero-length line segment")
            directed_lines.setdefault((start, end), []).append(index)

    pairs: list[tuple[int, int]] = []
    paired_indices: set[int] = set()
    orientations: set[str] = set()
    for index, (start, end, (clockwise, _)) in enumerate(segments):
        if clockwise is not None:
            continue
        reversed_indices = tuple(
            candidate for candidate in directed_lines.get((end, start), ()) if candidate > index
        )
        if not reversed_indices:
            continue
        if len(reversed_indices) != 1:
            raise IncompleteGerberEvidence("Gerber cut-in bridge identity is ambiguous")
        other = reversed_indices[0]
        if index in paired_indices or other in paired_indices:
            raise IncompleteGerberEvidence("Gerber cut-in bridges overlap ambiguously")
        if other == index + 1 or (index == 0 and other == len(segments) - 1):
            raise IncompleteGerberEvidence("Gerber cut-in bridge encloses an empty contour")
        if start[1] == end[1]:
            orientations.add("horizontal")
        elif start[0] == end[0]:
            orientations.add("vertical")
        else:
            raise IncompleteGerberEvidence("Gerber cut-in bridges must be horizontal or vertical")
        pairs.append((index, other))
        paired_indices.update((index, other))

    if len(pairs) > MAX_REGION_CUT_INS:
        raise IncompleteGerberEvidence("Gerber region exceeds the cut-in count limit")
    if len(orientations) > 1:
        raise IncompleteGerberEvidence("Gerber cut-ins in one contour must use the same direction")
    return tuple(pairs)


def _cut_in_rings(
    segments: tuple[_ArcSegment, ...], pairs: tuple[tuple[int, int], ...]
) -> tuple[tuple[_ArcSegment, ...], ...]:
    for index, segment in enumerate(segments):
        next_segment = segments[(index + 1) % len(segments)]
        if segment[1] != next_segment[0]:
            raise IncompleteGerberEvidence("Gerber cut-in contour segments are disconnected")

    removed = {index for pair in pairs for index in pair}
    remaining = set(range(len(segments))) - removed
    outgoing: dict[_Point, list[int]] = {}
    incoming: dict[_Point, list[int]] = {}
    for index in remaining:
        start, end, _ = segments[index]
        outgoing.setdefault(start, []).append(index)
        incoming.setdefault(end, []).append(index)

    vertices = set(outgoing) | set(incoming)
    if any(
        len(outgoing.get(point, ())) != 1 or len(incoming.get(point, ())) != 1 for point in vertices
    ):
        raise IncompleteGerberEvidence("Gerber cut-in does not split into simple closed contours")

    rings: list[tuple[_ArcSegment, ...]] = []
    unused = set(remaining)
    while unused:
        first = min(unused)
        origin = segments[first][0]
        current = first
        ring: list[_ArcSegment] = []
        while True:
            if current not in unused:
                raise IncompleteGerberEvidence("Gerber cut-in contour traversal is ambiguous")
            unused.remove(current)
            segment = segments[current]
            ring.append(segment)
            endpoint = segment[1]
            if endpoint == origin:
                break
            next_indices = outgoing.get(endpoint, ())
            if len(next_indices) != 1:
                raise IncompleteGerberEvidence("Gerber cut-in contour is not connected")
            current = next_indices[0]
        if len(ring) < 3:
            raise IncompleteGerberEvidence("Gerber cut-in produces a degenerate contour")
        rings.append(tuple(ring))
    return tuple(rings)


def region_primitive_geometries(
    primitive: object,
) -> tuple[_RegionGeometry, _RegionGeometry, int]:
    """Return definite and conservative copper geometry for a Gerber region."""
    region = cast(_ArcPolyPrimitive, primitive)
    segments = tuple(region.segments)
    if not segments or len(segments) > MAX_REGION_CONTOUR_SEGMENTS:
        raise IncompleteGerberEvidence("Gerber region contour exceeds its segment limit")
    cut_ins = _cut_in_pairs(segments)
    if not cut_ins:
        ring = _ring_geometry(segments)
        return ring.definite, ring.outer, ring.tessellation_segments

    rings = tuple(_ring_geometry(ring) for ring in _cut_in_rings(segments, cut_ins))
    shell_candidates = tuple(
        index
        for index, candidate in enumerate(rings)
        if all(
            index == other_index or candidate.nominal.contains(other.nominal)
            for other_index, other in enumerate(rings)
        )
    )
    if len(shell_candidates) != 1 or len(rings) < 2:
        raise IncompleteGerberEvidence("Gerber cut-in contours do not define one enclosing shell")

    shell_index = shell_candidates[0]
    shell = rings[shell_index]
    holes = tuple(ring for index, ring in enumerate(rings) if index != shell_index)
    for hole in holes:
        if shell.orientation == hole.orientation:
            raise IncompleteGerberEvidence("Gerber cut-in hole contour has the wrong direction")
        if shell.nominal.boundary.intersects(hole.nominal.boundary):
            raise IncompleteGerberEvidence("Gerber cut-in hole touches its enclosing contour")
        if (shell.approximate or hole.approximate) and not shell.definite.contains(hole.outer):
            raise IncompleteGerberEvidence(
                "Gerber curved cut-in hole is not safely inside its shell"
            )
    for index, hole in enumerate(holes):
        if any(
            (hole.outer if hole.approximate else hole.nominal).intersects(
                other.outer if other.approximate else other.nominal
            )
            for other in holes[index + 1 :]
        ):
            raise IncompleteGerberEvidence("Gerber cut-in holes overlap or touch")

    unary_union = import_module("shapely.ops").unary_union
    count = sum(ring.tessellation_segments for ring in rings)
    if count > MAX_REGION_CONTOUR_SEGMENTS:
        raise IncompleteGerberEvidence("Gerber region exceeds its contour-tessellation budget")
    if not any(ring.approximate for ring in rings):
        shape = shell.nominal.difference(unary_union(tuple(hole.nominal for hole in holes)))
        if shape.is_empty or not shape.is_valid or shape.area <= 0:
            raise IncompleteGerberEvidence("Gerber cut-in copper geometry is invalid")
        return shape, shape, count

    hole_definite = unary_union(tuple(hole.definite for hole in holes))
    hole_outer = unary_union(tuple(hole.outer for hole in holes))
    definite = shell.definite.difference(hole_outer)
    outer = shell.outer.difference(hole_definite)
    if (
        definite.is_empty
        or not definite.is_valid
        or outer.is_empty
        or not outer.is_valid
        or definite.area <= 0
        or outer.area <= 0
    ):
        raise IncompleteGerberEvidence("Gerber curved cut-in bounds are invalid or indeterminate")
    return definite, outer, count
