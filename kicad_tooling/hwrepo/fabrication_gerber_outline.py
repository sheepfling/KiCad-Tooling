"""Parse KiCad's bounded variable-vertex Outline aperture macros."""

from __future__ import annotations

import math
import re

from .fabrication_artwork_models import UnsupportedFabricationFormat
from .fabrication_gerber_regions import gerber_region_issue, rotate_gerber_polygon

_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_SUPPORTED_VERTEX_COUNTS = range(5, 9)


def parse_kicad_outline_macro(raw: str, name: str) -> tuple[str, int]:
    """Validate one exact KiCad Outline5P through Outline8P template."""
    sections = raw.split("*")
    match = re.fullmatch(r"AM(Outline([5-8]P))", sections[0].strip()) if sections else None
    if match is None:
        raise UnsupportedFabricationFormat(f"unsupported Gerber aperture macro in {name}")
    aperture_name, vertex_token = match.groups()
    vertex_count = int(vertex_token[:-1])
    primitives = tuple(
        section.strip()
        for section in sections[1:]
        if section.strip() and not section.strip().startswith("0")
    )
    expected = (
        "4",
        "1",
        str(vertex_count),
        *(f"${index}" for index in range(1, 2 * vertex_count + 1)),
        "$1",
        "$2",
        f"${2 * vertex_count + 1}",
    )
    if (
        len(primitives) != 1
        or tuple(value.strip() for value in primitives[0].split(",")) != expected
    ):
        raise UnsupportedFabricationFormat(
            f"unsupported KiCad {aperture_name} macro definition in {name}"
        )
    return aperture_name, vertex_count


def parse_kicad_outline_aperture(
    raw_values: str, vertex_count: int, name: str
) -> tuple[float, ...]:
    """Return one simple, closed, rotated polygon from an Outline aperture."""
    fields = tuple(value.strip() for value in raw_values.split("X"))
    expected_length = 2 * vertex_count + 1
    if vertex_count not in _SUPPORTED_VERTEX_COUNTS or len(fields) != expected_length:
        raise UnsupportedFabricationFormat(
            f"invalid KiCad Outline{vertex_count}P aperture parameters in {name}"
        )
    if any(_DECIMAL.fullmatch(value) is None for value in fields):
        raise UnsupportedFabricationFormat(
            f"invalid KiCad Outline{vertex_count}P aperture coordinates in {name}"
        )
    values = tuple(float(value) for value in fields)
    if any(not math.isfinite(value) for value in values):
        raise UnsupportedFabricationFormat(
            f"non-finite KiCad Outline{vertex_count}P aperture coordinates in {name}"
        )
    rotation = values[-1]
    if not 0 <= rotation < 360:
        raise UnsupportedFabricationFormat(
            f"unsupported KiCad Outline{vertex_count}P aperture rotation in {name}"
        )

    points = tuple(zip(values[:-1:2], values[1:-1:2], strict=True))
    closed = (*points, points[0])
    if issue := gerber_region_issue(list(closed)):
        raise UnsupportedFabricationFormat(
            f"invalid KiCad Outline{vertex_count}P aperture contour in {name}: {issue}"
        )
    rotated = rotate_gerber_polygon(closed, rotation)
    if issue := gerber_region_issue(list(rotated)):
        raise UnsupportedFabricationFormat(
            f"invalid rotated KiCad Outline{vertex_count}P aperture contour in {name}: {issue}"
        )
    return tuple(value for point in rotated for value in point)
