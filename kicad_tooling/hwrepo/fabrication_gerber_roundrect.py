"""Parse KiCad's bounded rounded-rectangle Gerber aperture representation."""

from __future__ import annotations

import math
import re

from .fabrication_artwork_models import UnsupportedFabricationFormat

_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_KICAD_ROUNDRECT_PRIMITIVES = (
    "4,1,4,$2,$3,$4,$5,$6,$7,$8,$9,$2,$3,0",
    "1,1,$1+$1,$2,$3",
    "1,1,$1+$1,$4,$5",
    "1,1,$1+$1,$6,$7",
    "1,1,$1+$1,$8,$9",
    "20,1,$1+$1,$2,$3,$4,$5,0",
    "20,1,$1+$1,$4,$5,$6,$7,0",
    "20,1,$1+$1,$6,$7,$8,$9,0",
    "20,1,$1+$1,$8,$9,$2,$3,0",
)
_ROUNDRECT_COORDINATE_TOLERANCE_MM = 0.000002


def validate_kicad_roundrect_macro(raw: str, name: str) -> None:
    """Accept only the known KiCad RoundRect macro primitive sequence."""
    sections = raw.split("*")
    if not sections or sections[0].strip() != "AMRoundRect":
        raise UnsupportedFabricationFormat(f"unsupported Gerber aperture macro in {name}")
    primitives = tuple(
        section.strip()
        for section in sections[1:]
        if section.strip() and not section.strip().startswith("0")
    )
    if primitives != _KICAD_ROUNDRECT_PRIMITIVES:
        raise UnsupportedFabricationFormat(
            f"unsupported Gerber RoundRect macro definition in {name}"
        )


def parse_kicad_roundrect_aperture(raw_sizes: str, name: str) -> tuple[float, ...]:
    """Return the dimensions and optional angle of a bounded KiCad aperture."""
    raw_values = re.split(r"[Xx]", raw_sizes)
    if len(raw_values) != 10 or any(_DECIMAL.fullmatch(value) is None for value in raw_values):
        raise UnsupportedFabricationFormat(f"invalid KiCad RoundRect aperture parameters in {name}")
    values = tuple(float(value) for value in raw_values)
    if any(not math.isfinite(value) for value in values):
        raise UnsupportedFabricationFormat(
            f"non-finite KiCad RoundRect aperture parameters in {name}"
        )
    radius = values[0]
    coordinates = values[1:9]
    rotation = values[9]
    if radius <= 0 or rotation != 0:
        raise UnsupportedFabricationFormat(
            f"unsupported KiCad RoundRect aperture radius or rotation in {name}"
        )
    corners = tuple(zip(coordinates[::2], coordinates[1::2], strict=True))
    if not _is_centered_rectangle(corners):
        raise UnsupportedFabricationFormat(
            f"unsupported KiCad RoundRect aperture corner coordinates in {name}"
        )
    first_side = _subtract(corners[1], corners[0])
    second_side = _subtract(corners[2], corners[1])
    width = math.hypot(*first_side) + 2 * radius
    height = math.hypot(*second_side) + 2 * radius
    if width <= 0 or height <= 0 or radius > min(width, height) / 2:
        raise UnsupportedFabricationFormat(f"invalid KiCad RoundRect aperture dimensions in {name}")
    if abs(first_side[1]) <= _ROUNDRECT_COORDINATE_TOLERANCE_MM:
        return width, height, radius
    if abs(first_side[0]) <= _ROUNDRECT_COORDINATE_TOLERANCE_MM:
        return height, width, radius
    angle = math.degrees(math.atan2(first_side[1], first_side[0])) % 180
    if angle == 0:
        return width, height, radius
    return width, height, radius, angle


def _is_centered_rectangle(corners: tuple[tuple[float, float], ...]) -> bool:
    """Accept four ordered, origin-centered corner centers for a rectangle."""
    if len(corners) != 4 or len(set(corners)) != 4:
        return False
    first, second, third, fourth = corners
    tolerance = _ROUNDRECT_COORDINATE_TOLERANCE_MM
    if any(abs(value) > tolerance for value in _add(first, third)):
        return False
    if any(abs(value) > tolerance for value in _add(second, fourth)):
        return False
    first_side = _subtract(second, first)
    second_side = _subtract(third, second)
    third_side = _subtract(fourth, third)
    fourth_side = _subtract(first, fourth)
    if any(abs(value) > 2 * tolerance for value in _add(first_side, third_side)):
        return False
    if any(abs(value) > 2 * tolerance for value in _add(second_side, fourth_side)):
        return False
    first_length, second_length = math.hypot(*first_side), math.hypot(*second_side)
    if min(first_length, second_length) <= 2 * tolerance:
        return False
    dot = first_side[0] * second_side[0] + first_side[1] * second_side[1]
    return abs(dot) <= 4 * tolerance * max(first_length, second_length)


def _add(first: tuple[float, float], second: tuple[float, float]) -> tuple[float, float]:
    return first[0] + second[0], first[1] + second[1]


def _subtract(first: tuple[float, float], second: tuple[float, float]) -> tuple[float, float]:
    return first[0] - second[0], first[1] - second[1]
