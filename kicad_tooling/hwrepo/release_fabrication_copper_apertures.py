"""Bounded Gerber aperture declarations and rectangular pad geometry."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from .release_fabrication_copper_regions import (
    CopperRegion,
    GerberInputError,
    Point2,
    point_in_region,
    point_segment_within,
)

PAD_APERTURE_FUNCTIONS = frozenset({"SMDPad", "ComponentPad", "ViaPad"})

_CIRCLE_APERTURE = re.compile(r"^%ADD(?P<code>\d+)C,(?P<diameter>\d+(?:\.\d+)?)\*%$")
_RECTANGLE_APERTURE = re.compile(
    r"^%ADD(?P<code>\d+)R,(?P<width>\d+(?:\.\d+)?)X(?P<height>\d+(?:\.\d+)?)\*%$"
)


@dataclass(frozen=True, slots=True)
class GerberAperture:
    """One positive X2 circular or axis-aligned rectangular aperture."""

    code: int
    shape: Literal["circle", "rectangle"]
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
    """Parse an exact supported circle or unrotated rectangle declaration."""
    circle = _CIRCLE_APERTURE.fullmatch(line)
    rectangle = _RECTANGLE_APERTURE.fullmatch(line)
    if circle is None and rectangle is None:
        return None
    if function is None:
        raise GerberInputError(
            f"{path.name}:{line_number} defines an aperture without an X2 function"
        )
    if circle is not None:
        diameter = _millimeters_to_nm(circle.group("diameter"), path, line_number)
        width_nm = height_nm = diameter
        code = int(circle.group("code"))
        shape: Literal["circle", "rectangle"] = "circle"
    else:
        match = rectangle
        if match is None:
            raise AssertionError("rectangle aperture match disappeared")
        width_nm = _millimeters_to_nm(match.group("width"), path, line_number)
        height_nm = _millimeters_to_nm(match.group("height"), path, line_number)
        code = int(match.group("code"))
        shape = "rectangle"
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
    )


def point_within_rectangular_pad_flash(
    point2: Point2,
    region: CopperRegion,
    tolerance2: int,
) -> bool:
    """Match a D356 point to a rectangle, including coordinate-rounding margin."""
    if (
        not region.is_pad_flash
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


def _millimeters_to_nm(value: str, path: Path, line_number: int) -> int:
    try:
        nm = Decimal(value) * 1_000_000
    except InvalidOperation as exc:
        raise GerberInputError(f"{path.name}:{line_number} has an invalid aperture size") from exc
    if nm != nm.to_integral_value():
        raise GerberInputError(f"{path.name}:{line_number} aperture is finer than 1 nm")
    return int(nm)
