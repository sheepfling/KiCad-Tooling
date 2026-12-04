"""Parse KiCad's bounded FreePoly aperture macro for chamfered pads."""

from __future__ import annotations

import math
import re

from .fabrication_artwork_models import UnsupportedFabricationFormat
from .fabrication_gerber_regions import gerber_region_issue, rotate_gerber_polygon

_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_MAX_VERTICES = 128


def parse_kicad_freepoly_macro(raw: str, name: str) -> tuple[float, ...]:
    """Return one closed, finite polygon from KiCad's FreePoly0 macro."""
    sections = raw.split("*")
    if not sections or sections[0].strip() != "AMFreePoly0":
        raise UnsupportedFabricationFormat(f"unsupported Gerber aperture macro in {name}")
    primitives = tuple(
        section.strip()
        for section in sections[1:]
        if section.strip() and not section.strip().startswith("0")
    )
    if len(primitives) != 1:
        raise UnsupportedFabricationFormat(f"unsupported KiCad FreePoly macro in {name}")
    fields = tuple(value.strip() for value in primitives[0].split(","))
    if len(fields) < 10 or fields[:2] != ("4", "1") or fields[-1] != "$1":
        raise UnsupportedFabricationFormat(f"unsupported KiCad FreePoly primitive in {name}")
    vertex_token = fields[2]
    if re.fullmatch(r"[0-9]+", vertex_token) is None:
        raise UnsupportedFabricationFormat(f"invalid KiCad FreePoly vertex count in {name}")
    vertex_count = int(vertex_token)
    if not 4 <= vertex_count <= _MAX_VERTICES:
        raise UnsupportedFabricationFormat(f"invalid KiCad FreePoly vertex count in {name}")
    coordinates = fields[3:-1]
    if len(coordinates) % 2 or any(_DECIMAL.fullmatch(value) is None for value in coordinates):
        raise UnsupportedFabricationFormat(f"invalid KiCad FreePoly coordinates in {name}")
    values = tuple(float(value) for value in coordinates)
    if any(not math.isfinite(value) for value in values):
        raise UnsupportedFabricationFormat(f"non-finite KiCad FreePoly coordinates in {name}")
    points = tuple(zip(values[::2], values[1::2], strict=True))
    while len(points) > vertex_count and points[-1] == points[-2] == points[0]:
        points = points[:-1]
    if len(points) != vertex_count or points[0] != points[-1]:
        raise UnsupportedFabricationFormat(f"invalid KiCad FreePoly contour in {name}")
    if issue := gerber_region_issue(list(points)):
        raise UnsupportedFabricationFormat(f"invalid KiCad FreePoly contour in {name}: {issue}")
    return tuple(value for point in points for value in point)


def parse_kicad_freepoly_aperture(
    raw_rotation: str, vertices: tuple[float, ...], name: str
) -> tuple[float, ...]:
    """Return a supported, rotated FreePoly flash aperture."""
    if _DECIMAL.fullmatch(raw_rotation) is None:
        raise UnsupportedFabricationFormat(f"invalid KiCad FreePoly rotation in {name}")
    rotation = float(raw_rotation)
    if not math.isfinite(rotation) or not 0 <= rotation < 360:
        raise UnsupportedFabricationFormat(f"unsupported KiCad FreePoly rotation in {name}")
    points = tuple(zip(vertices[::2], vertices[1::2], strict=True))
    rotated = rotate_gerber_polygon(points, rotation)
    if issue := gerber_region_issue(list(rotated)):
        raise UnsupportedFabricationFormat(
            f"invalid rotated KiCad FreePoly contour in {name}: {issue}"
        )
    return tuple(value for point in rotated for value in point)
