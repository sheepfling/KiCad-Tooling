"""Parse KiCad's bounded rotated capsule Gerber aperture representation."""

from __future__ import annotations

import math
import re

from .fabrication_artwork_models import UnsupportedFabricationFormat

_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_KICAD_HORIZOVAL_PRIMITIVES = (
    "20,1,$1,$2,$3,$4,$5,0",
    "1,1,$1,$2,$3",
    "1,1,$1,$4,$5",
)
_CENTER_TOLERANCE = 0.000001


def validate_kicad_horizoval_macro(raw: str, name: str) -> None:
    """Accept only the tested KiCad capsule line and two end-cap circles."""
    sections = raw.split("*")
    if not sections or sections[0].strip() != "AMHorizOval":
        raise UnsupportedFabricationFormat(f"unsupported Gerber aperture macro in {name}")
    primitives = tuple(
        section.strip()
        for section in sections[1:]
        if section.strip() and not section.strip().startswith("0")
    )
    if primitives != _KICAD_HORIZOVAL_PRIMITIVES:
        raise UnsupportedFabricationFormat(
            f"unsupported Gerber HorizOval macro definition in {name}"
        )


def parse_kicad_horizoval_aperture(raw_sizes: str, name: str) -> tuple[float, float, float]:
    """Return overall length, cap diameter, and centerline angle in degrees."""
    raw_values = re.split(r"[Xx]", raw_sizes)
    if len(raw_values) != 6 or any(_DECIMAL.fullmatch(value) is None for value in raw_values):
        raise UnsupportedFabricationFormat(f"invalid KiCad HorizOval aperture parameters in {name}")
    width, x1, y1, x2, y2, reserved_angle = (float(value) for value in raw_values)
    if not all(math.isfinite(value) for value in (width, x1, y1, x2, y2, reserved_angle)):
        raise UnsupportedFabricationFormat(
            f"non-finite KiCad HorizOval aperture parameters in {name}"
        )
    if width <= 0 or reserved_angle != 0:
        raise UnsupportedFabricationFormat(f"unsupported KiCad HorizOval dimensions in {name}")
    if abs(x1 + x2) > _CENTER_TOLERANCE or abs(y1 + y2) > _CENTER_TOLERANCE:
        raise UnsupportedFabricationFormat(
            f"off-center KiCad HorizOval aperture endpoints in {name}"
        )
    dx, dy = x2 - x1, y2 - y1
    centerline = math.hypot(dx, dy)
    if not math.isfinite(centerline) or centerline <= _CENTER_TOLERANCE:
        raise UnsupportedFabricationFormat(f"invalid KiCad HorizOval endpoint separation in {name}")
    length = centerline + width
    if not math.isfinite(length):
        raise UnsupportedFabricationFormat(f"invalid KiCad HorizOval length in {name}")
    angle = math.degrees(math.atan2(dy, dx)) % 180
    return length, width, angle
