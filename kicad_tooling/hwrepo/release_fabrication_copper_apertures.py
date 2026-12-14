"""Bounded Gerber aperture declarations and noncircular pad geometry."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from .release_fabrication_copper_obrounds import (
    obround_pad_flash_region,
    rotated_obround_pad_flash_region,
)
from .release_fabrication_copper_regions import (
    CopperRegion,
    GerberInputError,
    Point2,
    point_in_region,
    point_segment_within,
    validate_region_vertices,
)
from .release_fabrication_copper_roundrects import (
    is_bounded_roundrect_corner_set,
    roundrect_pad_flash_region,
)

PAD_APERTURE_FUNCTIONS = frozenset({"SMDPad", "ComponentPad", "ViaPad"})

_CIRCLE_APERTURE = re.compile(r"^%ADD(?P<code>\d+)C,(?P<diameter>\d+(?:\.\d+)?)\*%$")
_RECTANGLE_APERTURE = re.compile(
    r"^%ADD(?P<code>\d+)R,(?P<width>\d+(?:\.\d+)?)X(?P<height>\d+(?:\.\d+)?)\*%$"
)
_OBROUND_APERTURE = re.compile(
    r"^%ADD(?P<code>\d+)O,(?P<width>\d+(?:\.\d+)?)X(?P<height>\d+(?:\.\d+)?)\*%$"
)
_GERBER_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
_ROUNDRECT_APERTURE = re.compile(
    rf"^%ADD(?P<code>\d+)RoundRect,(?P<parameters>{_GERBER_NUMBER}(?:X{_GERBER_NUMBER})*)\*%$"
)
_ROTATED_RECTANGLE_APERTURE = re.compile(
    rf"^%ADD(?P<code>\d+)RotRect,(?P<width>{_GERBER_NUMBER})X"
    rf"(?P<height>{_GERBER_NUMBER})X(?P<rotation>{_GERBER_NUMBER})\*%$"
)
_ROTATED_OBROUND_APERTURE = re.compile(
    rf"^%ADD(?P<code>\d+)HorizOval,(?P<parameters>{_GERBER_NUMBER}(?:X{_GERBER_NUMBER})*)\*%$"
)


@dataclass(frozen=True, slots=True)
class GerberAperture:
    """One positive X2 circle or supported noncircular aperture."""

    code: int
    shape: Literal["circle", "rectangle", "obround", "roundrect"]
    width_nm: int
    height_nm: int
    function: str
    roundrect_radius_nm: int | None = None
    roundrect_corner_centers_nm: tuple[Point2, ...] = ()
    rotation_degrees: Decimal | None = None
    obround_cap_centers_nm: tuple[Point2, ...] = ()


def parse_aperture_definition(
    line: str,
    *,
    function: str | None,
    path: Path,
    line_number: int,
    macro_definitions: Mapping[str, bool] | None = None,
) -> GerberAperture | None:
    """Parse a supported circular, rectangular, obround, or rounded-rectangle aperture."""
    circle = _CIRCLE_APERTURE.fullmatch(line)
    rectangle = _RECTANGLE_APERTURE.fullmatch(line)
    obround = _OBROUND_APERTURE.fullmatch(line)
    roundrect = _ROUNDRECT_APERTURE.fullmatch(line)
    rotated_rectangle = _ROTATED_RECTANGLE_APERTURE.fullmatch(line)
    rotated_obround = _ROTATED_OBROUND_APERTURE.fullmatch(line)
    if (
        circle is None
        and rectangle is None
        and obround is None
        and roundrect is None
        and rotated_rectangle is None
        and rotated_obround is None
    ):
        return None
    if function is None:
        raise GerberInputError(
            f"{path.name}:{line_number} defines an aperture without an X2 function"
        )
    roundrect_radius_nm: int | None = None
    roundrect_corner_centers_nm: tuple[Point2, ...] = ()
    rotation_degrees: Decimal | None = None
    obround_cap_centers_nm: tuple[Point2, ...] = ()
    if circle is not None:
        diameter = _millimeters_to_nm(circle.group("diameter"), path, line_number)
        width_nm = height_nm = diameter
        code = int(circle.group("code"))
        shape: Literal["circle", "rectangle", "obround", "roundrect"] = "circle"
    elif rectangle is not None:
        match = rectangle
        width_nm = _millimeters_to_nm(match.group("width"), path, line_number)
        height_nm = _millimeters_to_nm(match.group("height"), path, line_number)
        code = int(match.group("code"))
        shape = "rectangle"
    elif obround is not None:
        match = obround
        width_nm = _millimeters_to_nm(match.group("width"), path, line_number)
        height_nm = _millimeters_to_nm(match.group("height"), path, line_number)
        code = int(match.group("code"))
        shape = "circle" if width_nm == height_nm else "obround"
    elif rotated_rectangle is not None:
        if not (macro_definitions or {}).get("RotRect", False):
            return None
        if function not in PAD_APERTURE_FUNCTIONS:
            raise GerberInputError(
                f"{path.name}:{line_number} uses an unsupported rotated-rectangle aperture function"
            )
        width_nm = _millimeters_to_nm(rotated_rectangle.group("width"), path, line_number)
        height_nm = _millimeters_to_nm(rotated_rectangle.group("height"), path, line_number)
        try:
            rotation_degrees = Decimal(rotated_rectangle.group("rotation"))
        except InvalidOperation as exc:
            raise GerberInputError(
                f"{path.name}:{line_number} has an invalid rotated-rectangle angle"
            ) from exc
        if not rotation_degrees.is_finite() or abs(rotation_degrees) > 360:
            raise GerberInputError(
                f"{path.name}:{line_number} has an unsupported rotated-rectangle angle"
            )
        code = int(rotated_rectangle.group("code"))
        shape = "rectangle"
    elif rotated_obround is not None:
        if not (macro_definitions or {}).get("HorizOval", False):
            return None
        if function not in PAD_APERTURE_FUNCTIONS:
            raise GerberInputError(
                f"{path.name}:{line_number} uses an unsupported rotated-obround aperture function"
            )
        values = rotated_obround.group("parameters").split("X")
        if len(values) != 6:
            raise GerberInputError(
                f"{path.name}:{line_number} has unsupported rotated-obround parameters"
            )
        width_nm = _millimeters_to_nm(values[0], path, line_number)
        height_nm = width_nm
        coordinates = tuple(_millimeters_to_nm(value, path, line_number) for value in values[1:5])
        obround_cap_centers_nm = (
            (coordinates[0], coordinates[1]),
            (coordinates[2], coordinates[3]),
        )
        try:
            rotation_degrees = Decimal(values[5])
        except InvalidOperation as exc:
            raise GerberInputError(
                f"{path.name}:{line_number} has an invalid rotated-obround angle"
            ) from exc
        if (
            not rotation_degrees.is_finite()
            or rotation_degrees != 0
            or obround_cap_centers_nm[0] == obround_cap_centers_nm[1]
            or any(
                abs(obround_cap_centers_nm[0][axis] + obround_cap_centers_nm[1][axis]) > 2
                for axis in (0, 1)
            )
        ):
            raise GerberInputError(f"{path.name}:{line_number} is not a supported rotated obround")
        code = int(rotated_obround.group("code"))
        shape = "obround"
    else:
        if roundrect is None or not (macro_definitions or {}).get("RoundRect", False):
            return None
        if function not in PAD_APERTURE_FUNCTIONS:
            raise GerberInputError(
                f"{path.name}:{line_number} uses an unsupported rounded-rectangle aperture function"
            )
        values = roundrect.group("parameters").split("X")
        if len(values) != 10:
            raise GerberInputError(
                f"{path.name}:{line_number} has unsupported rounded-rectangle parameters"
            )
        roundrect_radius_nm = _millimeters_to_nm(values[0], path, line_number)
        coordinates = tuple(_millimeters_to_nm(value, path, line_number) for value in values[1:9])
        try:
            rotation_degrees = Decimal(values[9])
        except InvalidOperation as exc:
            raise GerberInputError(
                f"{path.name}:{line_number} has an invalid rounded-rectangle rotation"
            ) from exc
        roundrect_corner_centers_nm = tuple(
            (coordinates[index], coordinates[index + 1]) for index in range(0, 8, 2)
        )
        if rotation_degrees != 0 or not is_bounded_roundrect_corner_set(
            roundrect_corner_centers_nm, roundrect_radius_nm
        ):
            raise GerberInputError(
                f"{path.name}:{line_number} is not a supported rounded rectangle"
            )
        side_lengths_nm = tuple(
            math.hypot(
                roundrect_corner_centers_nm[(index + 1) % 4][0]
                - roundrect_corner_centers_nm[index][0],
                roundrect_corner_centers_nm[(index + 1) % 4][1]
                - roundrect_corner_centers_nm[index][1],
            )
            for index in range(4)
        )
        width_nm = (
            math.ceil(max(side_lengths_nm[index] for index in (0, 2))) + 2 * roundrect_radius_nm
        )
        height_nm = (
            math.ceil(max(side_lengths_nm[index] for index in (1, 3))) + 2 * roundrect_radius_nm
        )
        code = int(roundrect.group("code"))
        shape = "roundrect"
    if width_nm <= 0 or height_nm <= 0:
        raise GerberInputError(f"{path.name}:{line_number} has a zero-sized aperture")
    return GerberAperture(
        code,
        shape,
        width_nm,
        height_nm,
        function,
        roundrect_radius_nm,
        roundrect_corner_centers_nm,
        rotation_degrees,
        obround_cap_centers_nm,
    )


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


def rotated_rectangle_pad_flash_region(
    aperture: GerberAperture,
    *,
    layer: str,
    layer_index: int,
    net: str,
    center2: Point2,
    path: Path,
    line_number: int,
) -> CopperRegion:
    """Bound a recognized KiCad RotRect macro at its declared pad orientation."""
    angle = aperture.rotation_degrees
    if aperture.shape != "rectangle" or angle is None:
        raise GerberInputError("A rotated rectangle pad flash needs a declared angle")
    radians = math.radians(float(angle % Decimal(360)))
    cosine, sine = math.cos(radians), math.sin(radians)
    half_width2, half_height2 = aperture.width_nm, aperture.height_nm
    x2, y2 = center2
    vertices2 = tuple(
        (
            x2 + round(local_x * cosine - local_y * sine),
            y2 + round(local_x * sine + local_y * cosine),
        )
        for local_x, local_y in (
            (-half_width2, -half_height2),
            (half_width2, -half_height2),
            (half_width2, half_height2),
            (-half_width2, half_height2),
        )
    )
    vertices = validate_region_vertices((*vertices2, vertices2[0]), path, line_number)
    return CopperRegion(
        layer,
        layer_index,
        net,
        vertices,
        boundary_error2=1,
        is_pad_flash=True,
        pad_flash_shape="rectangle",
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
    """Build one exact rectangular, bounded obround, or rounded pad-flash region."""
    if aperture.shape == "rectangle":
        if aperture.rotation_degrees is not None:
            return rotated_rectangle_pad_flash_region(
                aperture,
                layer=layer,
                layer_index=layer_index,
                net=net,
                center2=center2,
                path=path,
                line_number=line_number,
            )
        return rectangular_pad_flash_region(
            aperture,
            layer=layer,
            layer_index=layer_index,
            net=net,
            center2=center2,
        )
    if aperture.shape == "roundrect":
        if aperture.roundrect_radius_nm is None:
            raise GerberInputError("Rounded-rectangle pad flash is missing its corner radius")
        return roundrect_pad_flash_region(
            layer=layer,
            layer_index=layer_index,
            net=net,
            center2=center2,
            radius_nm=aperture.roundrect_radius_nm,
            corner_centers_nm=aperture.roundrect_corner_centers_nm,
            path=path,
            line_number=line_number,
        )
    if aperture.shape == "obround":
        if aperture.obround_cap_centers_nm:
            if aperture.function not in PAD_APERTURE_FUNCTIONS:
                raise GerberInputError(
                    "Only obround SMD, component, and via pad flashes are supported"
                )
            return rotated_obround_pad_flash_region(
                width_nm=aperture.width_nm,
                cap_centers_nm=(
                    aperture.obround_cap_centers_nm[0],
                    aperture.obround_cap_centers_nm[1],
                ),
                layer=layer,
                layer_index=layer_index,
                net=net,
                center2=center2,
                path=path,
                line_number=line_number,
            )
        if aperture.function not in PAD_APERTURE_FUNCTIONS:
            raise GerberInputError("Only obround SMD, component, and via pad flashes are supported")
        return obround_pad_flash_region(
            width_nm=aperture.width_nm,
            height_nm=aperture.height_nm,
            layer=layer,
            layer_index=layer_index,
            net=net,
            center2=center2,
            path=path,
            line_number=line_number,
        )
    raise GerberInputError(f"Unsupported {aperture.shape} pad flash")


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
            tolerance2 + region.boundary_error2,
        )
        for index in range(len(vertices))
    )


def point_within_obround_pad_flash(
    point2: Point2,
    region: CopperRegion,
    tolerance2: int,
) -> bool:
    """Match D356 points within a bounded obround pad approximation."""
    return _point_within_curved_pad_flash(point2, region, tolerance2, "obround")


def point_within_roundrect_pad_flash(
    point2: Point2,
    region: CopperRegion,
    tolerance2: int,
) -> bool:
    """Match D356 points within a bounded rounded-rectangle pad approximation."""
    return _point_within_curved_pad_flash(point2, region, tolerance2, "roundrect")


def _point_within_curved_pad_flash(
    point2: Point2,
    region: CopperRegion,
    tolerance2: int,
    shape: Literal["obround", "roundrect"],
) -> bool:
    if not region.is_pad_flash or region.pad_flash_shape != shape or region.holes2:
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
    if region.pad_flash_shape == "roundrect":
        return point_within_roundrect_pad_flash(point2, region, tolerance2)
    return False


def _millimeters_to_nm(value: str, path: Path, line_number: int) -> int:
    try:
        nm = Decimal(value) * 1_000_000
    except InvalidOperation as exc:
        raise GerberInputError(f"{path.name}:{line_number} has an invalid aperture size") from exc
    if nm != nm.to_integral_value():
        raise GerberInputError(f"{path.name}:{line_number} aperture is finer than 1 nm")
    return int(nm)
