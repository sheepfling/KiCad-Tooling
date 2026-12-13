"""Bounded geometry for KiCad rounded-rectangle Gerber pad macros."""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

from .release_fabrication_copper_arcs import GerberArc, arc_polyline
from .release_fabrication_copper_regions import (
    MAX_REGION_VERTICES,
    CopperRegion,
    GerberInputError,
    Point2,
    validate_region_vertices,
)

_PAD_CURVE_MAX_CHORD_ERROR2 = 500


def is_bounded_roundrect_corner_set(corners_nm: Sequence[Point2], radius_nm: int) -> bool:
    """Accept only a counterclockwise rectangle within Gerber coordinate rounding."""
    if radius_nm <= 0 or len(corners_nm) != 4 or len(set(corners_nm)) != 4:
        return False
    doubled_area = sum(
        corners_nm[index][0] * corners_nm[(index + 1) % 4][1]
        - corners_nm[index][1] * corners_nm[(index + 1) % 4][0]
        for index in range(4)
    )
    if doubled_area <= 0:
        return False

    edges = tuple(
        (
            corners_nm[(index + 1) % 4][0] - corners_nm[index][0],
            corners_nm[(index + 1) % 4][1] - corners_nm[index][1],
        )
        for index in range(4)
    )
    if any(edge == (0, 0) for edge in edges):
        return False
    if any(
        edges[index][0] * edges[(index + 1) % 4][1] - edges[index][1] * edges[(index + 1) % 4][0]
        <= 0
        for index in range(4)
    ):
        return False
    if any(
        abs(corners_nm[0][axis] + corners_nm[2][axis] - corners_nm[1][axis] - corners_nm[3][axis])
        > 2
        for axis in range(2)
    ):
        return False

    first, second = edges[0], edges[1]
    dot = first[0] * second[0] + first[1] * second[1]
    rounding_bound = sum(map(abs, first)) + sum(map(abs, second)) + 4
    return abs(dot) <= rounding_bound


def roundrect_pad_flash_region(
    *,
    layer: str,
    layer_index: int,
    net: str,
    center2: Point2,
    radius_nm: int,
    corner_centers_nm: Sequence[Point2],
    path: Path,
    line_number: int,
) -> CopperRegion:
    """Bound a KiCad rounded-rectangle flash at any supported pad orientation."""
    if not is_bounded_roundrect_corner_set(corner_centers_nm, radius_nm):
        raise GerberInputError(
            f"{path.name}:{line_number} is not a bounded oriented rounded rectangle"
        )

    vertices2: list[Point2] = []
    boundary_error2 = 0
    radius2 = 2 * radius_nm
    for index, (x_nm, y_nm) in enumerate(corner_centers_nm):
        previous = corner_centers_nm[index - 1]
        following = corner_centers_nm[(index + 1) % 4]
        previous_edge = (x_nm - previous[0], y_nm - previous[1])
        following_edge = (following[0] - x_nm, following[1] - y_nm)
        previous_offset = _outward_offset2(previous_edge, radius2)
        following_offset = _outward_offset2(following_edge, radius2)
        corner2 = (center2[0] + x_nm * 2, center2[1] + y_nm * 2)
        start2 = (corner2[0] + previous_offset[0], corner2[1] + previous_offset[1])
        end2 = (corner2[0] + following_offset[0], corner2[1] + following_offset[1])
        sampled = arc_polyline(
            start2,
            end2,
            GerberArc(corner2, clockwise=False),
            max_chord_error2=_PAD_CURVE_MAX_CHORD_ERROR2,
        )
        vertices2.extend(sampled.points2)
        boundary_error2 = max(boundary_error2, sampled.error2)

    if len(vertices2) > MAX_REGION_VERTICES:
        raise GerberInputError(
            f"{path.name}:{line_number} rounded-rectangle pad flash exceeds "
            f"{MAX_REGION_VERTICES} bounded vertices"
        )
    vertices = validate_region_vertices((*vertices2, vertices2[0]), path, line_number)
    return CopperRegion(
        layer,
        layer_index,
        net,
        vertices,
        boundary_error2=boundary_error2,
        is_pad_flash=True,
        pad_flash_shape="roundrect",
    )


def _outward_offset2(edge: Point2, radius2: int) -> Point2:
    length = math.hypot(*edge)
    return (round(edge[1] * radius2 / length), round(-edge[0] * radius2 / length))
