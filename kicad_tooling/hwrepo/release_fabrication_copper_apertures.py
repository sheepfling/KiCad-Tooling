"""Bounded Gerber aperture declarations and rectangular pad geometry."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from .release_fabrication_copper_arcs import GerberArc, arc_polyline
from .release_fabrication_copper_regions import (
    MAX_REGION_VERTICES,
    CopperRegion,
    GerberInputError,
    Point2,
    point_in_region,
    point_segment_within,
    validate_region_vertices,
)

PAD_APERTURE_FUNCTIONS = frozenset({"SMDPad", "ComponentPad", "ViaPad"})

_CIRCLE_APERTURE = re.compile(r"^%ADD(?P<code>\d+)C,(?P<diameter>\d+(?:\.\d+)?)\*%$")
_RECTANGLE_APERTURE = re.compile(
    r"^%ADD(?P<code>\d+)R,(?P<width>\d+(?:\.\d+)?)X(?P<height>\d+(?:\.\d+)?)\*%$"
)
_OBROUND_APERTURE = re.compile(
    r"^%ADD(?P<code>\d+)O,(?P<width>\d+(?:\.\d+)?)X(?P<height>\d+(?:\.\d+)?)\*%$"
)
_OBROUND_MAX_CHORD_ERROR2 = 500


@dataclass(frozen=True, slots=True)
class GerberAperture:
    """One positive X2 circle or unrotated rectangular/obround aperture."""

    code: int
    shape: Literal["circle", "rectangle", "obround"]
    width_nm: int
    height_nm: int
    function: str


def parse_aperture_definition(
    line: str,
    *,
    function: str | None,
    path: Path,
    line_number: int,
) -> GerberAperture | None:
    """Parse an exact supported circle or unrotated rectangle/obround declaration."""
    circle = _CIRCLE_APERTURE.fullmatch(line)
    rectangle = _RECTANGLE_APERTURE.fullmatch(line)
    obround = _OBROUND_APERTURE.fullmatch(line)
    if circle is None and rectangle is None and obround is None:
        return None
    if function is None:
        raise GerberInputError(
            f"{path.name}:{line_number} defines an aperture without an X2 function"
        )
    if circle is not None:
        diameter = _millimeters_to_nm(circle.group("diameter"), path, line_number)
        width_nm = height_nm = diameter
        code = int(circle.group("code"))
        shape: Literal["circle", "rectangle", "obround"] = "circle"
    elif rectangle is not None:
        match = rectangle
        width_nm = _millimeters_to_nm(match.group("width"), path, line_number)
        height_nm = _millimeters_to_nm(match.group("height"), path, line_number)
        code = int(match.group("code"))
        shape = "rectangle"
    else:
        match = obround
        if match is None:
            raise AssertionError("obround aperture match disappeared")
        width_nm = _millimeters_to_nm(match.group("width"), path, line_number)
        height_nm = _millimeters_to_nm(match.group("height"), path, line_number)
        code = int(match.group("code"))
        shape = "circle" if width_nm == height_nm else "obround"
    if width_nm <= 0 or height_nm <= 0:
        raise GerberInputError(f"{path.name}:{line_number} has a zero-sized aperture")
    return GerberAperture(code, shape, width_nm, height_nm, function)


def rectangular_pad_flash_region(
    aperture: GerberAperture,
    *,
    layer: str,
    layer_index: int,
    net: str,
    center2: Point2,
) -> CopperRegion:
    """Represent one axis-aligned rectangular pad flash as an exact polygon."""
    if aperture.shape != "rectangle" or aperture.function not in PAD_APERTURE_FUNCTIONS:
        raise GerberInputError("Only rectangular SMD, component, and via pad flashes are supported")
    half_width2 = aperture.width_nm
    half_height2 = aperture.height_nm
    x2, y2 = center2
    return CopperRegion(
        layer,
        layer_index,
        net,
        (
            (x2 - half_width2, y2 - half_height2),
            (x2 + half_width2, y2 - half_height2),
            (x2 + half_width2, y2 + half_height2),
            (x2 - half_width2, y2 + half_height2),
        ),
        is_pad_flash=True,
        pad_flash_shape="rectangle",
    )


def obround_pad_flash_region(
    aperture: GerberAperture,
    *,
    layer: str,
    layer_index: int,
    net: str,
    center2: Point2,
    path: Path,
    line_number: int,
) -> CopperRegion:
    """Bound an axis-aligned obround pad flash with sampled semicircles."""
    if aperture.shape != "obround" or aperture.function not in PAD_APERTURE_FUNCTIONS:
        raise GerberInputError("Only obround SMD, component, and via pad flashes are supported")

    width_nm, height_nm = aperture.width_nm, aperture.height_nm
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
        max_chord_error2=_OBROUND_MAX_CHORD_ERROR2,
    )
    second_arc = arc_polyline(
        second_start,
        second_end,
        GerberArc(second_center, clockwise=second_clockwise),
        max_chord_error2=_OBROUND_MAX_CHORD_ERROR2,
    )
    vertices2 = (*first_arc.points2, *second_arc.points2)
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
        boundary_error2=max(first_arc.error2, second_arc.error2),
        is_pad_flash=True,
        pad_flash_shape="obround",
    )


def pad_flash_region(
    aperture: GerberAperture,
    *,
    layer: str,
    layer_index: int,
    net: str,
    center2: Point2,
    path: Path,
    line_number: int,
) -> CopperRegion:
    """Build an exact rectangular or bounded obround pad-flash region."""
    if aperture.shape == "rectangle":
        return rectangular_pad_flash_region(
            aperture,
            layer=layer,
            layer_index=layer_index,
            net=net,
            center2=center2,
        )
    return obround_pad_flash_region(
        aperture,
        layer=layer,
        layer_index=layer_index,
        net=net,
        center2=center2,
        path=path,
        line_number=line_number,
    )


def point_within_rectangular_pad_flash(
    point2: Point2,
    region: CopperRegion,
    tolerance2: int,
) -> bool:
    """Match a D356 point to a rectangle, including coordinate-rounding margin."""
    if (
        not region.is_pad_flash
        or region.pad_flash_shape != "rectangle"
        or region.holes2
        or region.boundary_error2
        or len(region.vertices2) != 4
    ):
        return False
    if point_in_region(point2, region) is True:
        return True
    vertices = region.vertices2
    return any(
        point_segment_within(
            point2,
            vertices[index],
            vertices[(index + 1) % len(vertices)],
            tolerance2,
        )
        for index in range(len(vertices))
    )


def point_within_obround_pad_flash(
    point2: Point2,
    region: CopperRegion,
    tolerance2: int,
) -> bool:
    """Match D356 points within a bounded obround pad approximation."""
    if not region.is_pad_flash or region.pad_flash_shape != "obround" or region.holes2:
        return False
    if point_in_region(point2, region) is True:
        return True
    margin2 = tolerance2 + region.boundary_error2
    return any(
        point_segment_within(
            point2,
            region.vertices2[index],
            region.vertices2[(index + 1) % len(region.vertices2)],
            margin2,
        )
        for index in range(len(region.vertices2))
    )


def point_within_pad_flash_region(
    point2: Point2,
    region: CopperRegion,
    tolerance2: int,
) -> bool:
    """Dispatch D356 matching to the known pad-flash geometry profile."""
    if region.pad_flash_shape == "rectangle":
        return point_within_rectangular_pad_flash(point2, region, tolerance2)
    if region.pad_flash_shape == "obround":
        return point_within_obround_pad_flash(point2, region, tolerance2)
    return False


def _millimeters_to_nm(value: str, path: Path, line_number: int) -> int:
    try:
        nm = Decimal(value) * 1_000_000
    except InvalidOperation as exc:
        raise GerberInputError(f"{path.name}:{line_number} has an invalid aperture size") from exc
    if nm != nm.to_integral_value():
        raise GerberInputError(f"{path.name}:{line_number} aperture is finer than 1 nm")
    return int(nm)
