"""Bounded capsule geometry for Gerber obround pad flashes."""

from __future__ import annotations

from math import hypot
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


def obround_pad_flash_region(
    *,
    width_nm: int,
    height_nm: int,
    layer: str,
    layer_index: int,
    net: str,
    center2: Point2,
    path: Path,
    line_number: int,
) -> CopperRegion:
    """Bound an axis-aligned obround pad flash with sampled semicircles."""
    if width_nm <= 0 or height_nm <= 0:
        raise GerberInputError("An obround pad flash must have positive dimensions")

    center_x2, center_y2 = center2
    minor_nm = min(width_nm, height_nm)
    centerline_offset2 = abs(width_nm - height_nm)
    if width_nm > height_nm:
        first_center = (center_x2 + centerline_offset2, center_y2)
        second_center = (center_x2 - centerline_offset2, center_y2)
        first_start = (first_center[0], center_y2 - minor_nm)
        first_end = (first_center[0], center_y2 + minor_nm)
        second_start = (second_center[0], center_y2 + minor_nm)
        second_end = (second_center[0], center_y2 - minor_nm)
        first_clockwise = second_clockwise = False
    else:
        top_center = (center_x2, center_y2 - centerline_offset2)
        bottom_center = (center_x2, center_y2 + centerline_offset2)
        first_start = (center_x2 + minor_nm, top_center[1])
        first_end = (center_x2 - minor_nm, top_center[1])
        second_start = (center_x2 - minor_nm, bottom_center[1])
        second_end = (center_x2 + minor_nm, bottom_center[1])
        first_center, second_center = top_center, bottom_center
        first_clockwise = second_clockwise = True

    first_arc = arc_polyline(
        first_start,
        first_end,
        GerberArc(first_center, clockwise=first_clockwise),
        max_chord_error2=_PAD_CURVE_MAX_CHORD_ERROR2,
    )
    second_arc = arc_polyline(
        second_start,
        second_end,
        GerberArc(second_center, clockwise=second_clockwise),
        max_chord_error2=_PAD_CURVE_MAX_CHORD_ERROR2,
    )
    vertices2 = (*first_arc.points2, *second_arc.points2)
    return _obround_region(
        vertices2,
        layer=layer,
        layer_index=layer_index,
        net=net,
        path=path,
        line_number=line_number,
        boundary_error2=max(first_arc.error2, second_arc.error2),
    )


def rotated_obround_pad_flash_region(
    *,
    width_nm: int,
    cap_centers_nm: tuple[Point2, Point2],
    layer: str,
    layer_index: int,
    net: str,
    center2: Point2,
    path: Path,
    line_number: int,
) -> CopperRegion:
    """Bound a capsule from the exact cap centers in KiCad's HorizOval macro."""
    if width_nm <= 0 or cap_centers_nm[0] == cap_centers_nm[1]:
        raise GerberInputError("A rotated obround pad flash needs positive size and distinct caps")

    first_center = (
        center2[0] + 2 * cap_centers_nm[0][0],
        center2[1] + 2 * cap_centers_nm[0][1],
    )
    second_center = (
        center2[0] + 2 * cap_centers_nm[1][0],
        center2[1] + 2 * cap_centers_nm[1][1],
    )
    axis_x = second_center[0] - first_center[0]
    axis_y = second_center[1] - first_center[1]
    axis_length = hypot(axis_x, axis_y)
    if axis_length == 0:
        raise GerberInputError("A rotated obround pad flash has coincident cap centers")

    normal = (round(-axis_y * width_nm / axis_length), round(axis_x * width_nm / axis_length))
    first_start = (first_center[0] - normal[0], first_center[1] - normal[1])
    first_end = (first_center[0] + normal[0], first_center[1] + normal[1])
    second_start = (second_center[0] - normal[0], second_center[1] - normal[1])
    second_end = (second_center[0] + normal[0], second_center[1] + normal[1])
    first_arc = arc_polyline(
        first_end,
        first_start,
        GerberArc(first_center, clockwise=False),
        max_chord_error2=_PAD_CURVE_MAX_CHORD_ERROR2,
    )
    second_arc = arc_polyline(
        second_start,
        second_end,
        GerberArc(second_center, clockwise=False),
        max_chord_error2=_PAD_CURVE_MAX_CHORD_ERROR2,
    )
    vertices2 = (
        first_start,
        second_start,
        *second_arc.points2[1:],
        first_end,
        *first_arc.points2[1:-1],
    )
    return _obround_region(
        vertices2,
        layer=layer,
        layer_index=layer_index,
        net=net,
        path=path,
        line_number=line_number,
        boundary_error2=max(first_arc.error2, second_arc.error2) + 2,
    )


def _obround_region(
    vertices2: tuple[Point2, ...],
    *,
    layer: str,
    layer_index: int,
    net: str,
    path: Path,
    line_number: int,
    boundary_error2: int,
) -> CopperRegion:
    if len(vertices2) > MAX_REGION_VERTICES:
        raise GerberInputError(
            f"{path.name}:{line_number} obround pad flash exceeds "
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
        pad_flash_shape="obround",
    )
