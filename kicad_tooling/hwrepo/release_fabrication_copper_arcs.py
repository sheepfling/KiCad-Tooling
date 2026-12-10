"""Conservative geometry helpers for circularly stroked X2 Gerber arcs."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .release_fabrication_copper_regions import GerberInputError, Point2, segments_within

_ARC_CHORD_ERROR2 = 20
_ARC_CONTACT_MARGIN2 = 24
_ARC_MIN_STABLE_LENGTH2 = 4_000
_MAX_ARC_SEGMENTS = 8_192
_MAX_SEGMENT_PAIRS = 1_000_000


@dataclass(frozen=True, slots=True)
class GerberArc:
    """One multi-quadrant circular interpolation segment."""

    center2: Point2
    clockwise: bool


@dataclass(frozen=True, slots=True)
class ArcPolyline:
    """A deterministic chord approximation and its doubled-nanometer error bound."""

    points2: tuple[Point2, ...]
    error2: int


def arc_polyline(start2: Point2, end2: Point2, arc: GerberArc) -> ArcPolyline:
    """Approximate a supported arc with bounded chords, rejecting unstable or huge arcs."""
    center_x, center_y = arc.center2
    start_radius = math.hypot(start2[0] - center_x, start2[1] - center_y)
    end_radius = math.hypot(end2[0] - center_x, end2[1] - center_y)
    if start_radius == 0 or abs(start_radius - end_radius) > 4:
        raise GerberInputError("Gerber arc start and end radii do not agree within 2 nm")

    radius2 = (start_radius + end_radius) / 2
    start_angle = math.atan2(start2[1] - center_y, start2[0] - center_x)
    end_angle = math.atan2(end2[1] - center_y, end2[0] - center_x)
    if start2 == end2:
        sweep = math.tau
    elif arc.clockwise:
        sweep = (start_angle - end_angle) % math.tau
    else:
        sweep = (end_angle - start_angle) % math.tau

    minimum_arc_length2 = (
        radius2 * math.tau if start2 == end2 else radius2 * min(sweep, math.tau - sweep)
    )
    if minimum_arc_length2 < _ARC_MIN_STABLE_LENGTH2:
        raise GerberInputError("Gerber arc is shorter than the supported 2 um stability bound")

    maximum_step = 2 * math.acos(max(-1.0, min(1.0, 1 - _ARC_CHORD_ERROR2 / radius2)))
    if maximum_step == 0:
        maximum_step = math.sqrt(8 * _ARC_CHORD_ERROR2 / radius2)
    segment_count = max(1, math.ceil(sweep / maximum_step))
    if segment_count > _MAX_ARC_SEGMENTS:
        raise GerberInputError(
            f"Gerber arc needs more than {_MAX_ARC_SEGMENTS} bounded geometry chords"
        )

    direction = -1 if arc.clockwise else 1
    points = [start2]
    for index in range(1, segment_count):
        angle = start_angle + direction * sweep * index / segment_count
        points.append(
            (
                round(center_x + radius2 * math.cos(angle)),
                round(center_y + radius2 * math.sin(angle)),
            )
        )
    points.append(end2)
    return ArcPolyline(tuple(points), _ARC_CONTACT_MARGIN2)


def arc_bounds(
    start2: Point2, end2: Point2, arc: GerberArc, stroke_radius2: int
) -> tuple[int, int, int, int]:
    """Return a safe full-circle bound for spatial-index candidate discovery."""
    points = arc_polyline(start2, end2, arc).points2
    center_x, center_y = arc.center2
    radius = max(
        math.ceil(math.hypot(point[0] - center_x, point[1] - center_y)) for point in points
    )
    extent = radius + stroke_radius2
    return center_x - extent, center_y - extent, center_x + extent, center_y + extent


def arc_stroke_contact(
    first_start2: Point2,
    first_end2: Point2,
    first_arc: GerberArc | None,
    first_radius2: int,
    second_start2: Point2,
    second_end2: Point2,
    second_arc: GerberArc | None,
    second_radius2: int,
) -> bool | None:
    """Classify two stroked paths; return None when chord tolerance affects contact."""
    first = (
        arc_polyline(first_start2, first_end2, first_arc)
        if first_arc is not None
        else ArcPolyline((first_start2, first_end2), 0)
    )
    second = (
        arc_polyline(second_start2, second_end2, second_arc)
        if second_arc is not None
        else ArcPolyline((second_start2, second_end2), 0)
    )
    margin = first.error2 + second.error2
    contact_radius = first_radius2 + second_radius2
    definite_radius = contact_radius - margin
    possible_radius = contact_radius + margin
    has_possible_contact = False

    first_segments = tuple(zip(first.points2, first.points2[1:]))
    second_segments = tuple(zip(second.points2, second.points2[1:]))
    if len(first_segments) * len(second_segments) > _MAX_SEGMENT_PAIRS:
        raise GerberInputError("Gerber arc pair exceeds the supported contact-analysis budget")

    for first_a, first_b in first_segments:
        for second_a, second_b in second_segments:
            if not _segment_bounds_near(first_a, first_b, second_a, second_b, possible_radius):
                continue
            if segments_within(first_a, first_b, second_a, second_b, possible_radius):
                has_possible_contact = True
            if definite_radius >= 0 and segments_within(
                first_a, first_b, second_a, second_b, definite_radius
            ):
                return True
    return None if has_possible_contact else False


def arc_may_touch_region(
    start2: Point2,
    end2: Point2,
    arc: GerberArc,
    stroke_radius2: int,
    region_points2: tuple[Point2, ...],
) -> bool:
    """Fail closed when a stroked arc's full-circle bound overlaps a copper region."""
    min_x, min_y, max_x, max_y = arc_bounds(start2, end2, arc, stroke_radius2)
    region_min_x = min(point[0] for point in region_points2)
    region_min_y = min(point[1] for point in region_points2)
    region_max_x = max(point[0] for point in region_points2)
    region_max_y = max(point[1] for point in region_points2)
    return not (
        max_x < region_min_x or region_max_x < min_x or max_y < region_min_y or region_max_y < min_y
    )


def _segment_bounds_near(
    first_start: Point2,
    first_end: Point2,
    second_start: Point2,
    second_end: Point2,
    radius2: int,
) -> bool:
    return not (
        max(first_start[0], first_end[0]) + radius2 < min(second_start[0], second_end[0])
        or max(second_start[0], second_end[0]) + radius2 < min(first_start[0], first_end[0])
        or max(first_start[1], first_end[1]) + radius2 < min(second_start[1], second_end[1])
        or max(second_start[1], second_end[1]) + radius2 < min(first_start[1], first_end[1])
    )
