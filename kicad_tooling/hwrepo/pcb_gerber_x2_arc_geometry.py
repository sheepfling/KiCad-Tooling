"""Bounded polygon approximations for source-attributed Gerber arc strokes."""

from __future__ import annotations

import math
from collections.abc import Callable
from importlib import import_module
from typing import Protocol, cast

from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_geometry_types import GerberX2Geometry as _Geometry

ARC_RADIUS_TOLERANCE_MM = 2e-6
MAX_ARC_SEGMENTS = 4096


class _ArcPrimitive(Protocol):
    x1: float
    y1: float
    x2: float
    y2: float
    cx: float
    cy: float
    clockwise: bool
    width: float


def circular_arc_points(
    start: tuple[float, float],
    end: tuple[float, float],
    center: tuple[float, float],
    clockwise: bool,
    *,
    maximum_sagitta: float,
) -> tuple[tuple[tuple[float, float], ...], float, int]:
    """Sample a circular path within a sagitta bound and report its error."""
    values = (*start, *end, *center, maximum_sagitta)
    if not all(math.isfinite(value) for value in values) or maximum_sagitta <= 0:
        raise IncompleteGerberEvidence("Gerber arc has non-finite coordinates or precision")

    start_radius = math.hypot(start[0] - center[0], start[1] - center[1])
    end_radius = math.hypot(end[0] - center[0], end[1] - center[1])
    if start_radius <= 0 or end_radius <= 0:
        raise IncompleteGerberEvidence("Gerber arc has a zero radius")
    radius_difference = abs(start_radius - end_radius)
    if radius_difference > ARC_RADIUS_TOLERANCE_MM:
        raise IncompleteGerberEvidence("Gerber arc endpoint radii do not match")

    radius = (start_radius + end_radius) / 2
    radial_error = radius_difference / 2
    start_angle = math.atan2(start[1] - center[1], start[0] - center[0])
    end_angle = math.atan2(end[1] - center[1], end[0] - center[0])
    if start == end:
        sweep = -math.tau if clockwise else math.tau
    elif clockwise:
        sweep = -((start_angle - end_angle) % math.tau)
    else:
        sweep = (end_angle - start_angle) % math.tau
    if sweep == 0:
        raise IncompleteGerberEvidence("Gerber arc has no angular span")

    maximum_step = 2 * math.acos(1 - maximum_sagitta / radius)
    if not math.isfinite(maximum_step) or maximum_step <= 0:
        raise IncompleteGerberEvidence("Gerber arc cannot be safely tessellated")
    segment_count = math.ceil(abs(sweep) / maximum_step)
    if segment_count > MAX_ARC_SEGMENTS:
        raise IncompleteGerberEvidence("Gerber arc exceeds the supported tessellation limit")
    step = sweep / segment_count
    sagitta = radius * (1 - math.cos(abs(step) / 2))
    approximation_error = radial_error + sagitta
    points = [start]
    points.extend(
        (
            center[0] + radius * math.cos(start_angle + step * index),
            center[1] + radius * math.sin(start_angle + step * index),
        )
        for index in range(1, segment_count)
    )
    points.append(end)
    return tuple(points), approximation_error, segment_count


def arc_primitive_geometries(
    primitive: object,
    outer_round_radius: Callable[[float], float],
) -> tuple[_Geometry, _Geometry, int]:
    """Return definite and conservative copper shapes plus tessellation cost.

    The circular centerline is sampled so the chord sagitta stays below 0.1%
    of the stroke radius. That sagitta and any accepted endpoint-radius
    discrepancy shrink the definite buffer and expand the candidate buffer.
    Arcs whose inputs or required tessellation exceed this bounded profile fail
    closed.
    """
    arc = cast(_ArcPrimitive, primitive)
    if not math.isfinite(arc.width) or arc.width <= 0:
        raise IncompleteGerberEvidence(
            "Gerber arc has non-finite coordinates or non-positive width"
        )
    stroke_radius = arc.width / 2
    maximum_sagitta = min(
        math.hypot(arc.x1 - arc.cx, arc.y1 - arc.cy) * 1e-5,
        stroke_radius * 1e-3,
    )
    points, approximation_error, segment_count = circular_arc_points(
        (arc.x1, arc.y1),
        (arc.x2, arc.y2),
        (arc.cx, arc.cy),
        arc.clockwise,
        maximum_sagitta=maximum_sagitta,
    )
    definite_radius = stroke_radius - approximation_error
    if definite_radius <= 0:
        raise IncompleteGerberEvidence("Gerber arc has no definite copper at supported precision")

    line = cast(_Geometry, import_module("shapely.geometry").LineString(points))
    if line.is_empty or not line.is_valid:
        raise IncompleteGerberEvidence("Gerber arc centerline is invalid")

    buffer_options = {
        "cap_style": "round",
        "join_style": "round",
        "quad_segs": 128,
    }
    definite = line.buffer(definite_radius, **buffer_options)
    outer_radius = outer_round_radius(stroke_radius + approximation_error)
    outer = line.buffer(outer_radius, **buffer_options)
    if definite.is_empty or not definite.is_valid or outer.is_empty or not outer.is_valid:
        raise IncompleteGerberEvidence("Gerber arc stroke geometry is empty or invalid")
    return definite, outer, segment_count
