"""Parse KiCad's bounded rotated-rectangle Gerber aperture representation."""

from __future__ import annotations

import math
import re

from .fabrication_artwork_models import UnsupportedFabricationFormat

_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_KICAD_ROTRECT_PRIMITIVES = ("21,1,$1,$2,0,0,$3",)


def validate_kicad_rotrect_macro(raw: str, name: str) -> None:
    """Accept only the tested KiCad RotRect rectangle primitive."""
    sections = raw.split("*")
    if not sections or sections[0].strip() != "AMRotRect":
        raise UnsupportedFabricationFormat(f"unsupported Gerber aperture macro in {name}")
    primitives = tuple(
        section.strip()
        for section in sections[1:]
        if section.strip() and not section.strip().startswith("0")
    )
    if primitives != _KICAD_ROTRECT_PRIMITIVES:
        raise UnsupportedFabricationFormat(f"unsupported Gerber RotRect macro definition in {name}")


def parse_kicad_rotrect_aperture(raw_sizes: str, name: str) -> tuple[float, float, float]:
    """Return width, height, and symmetry-normalized angle for a KiCad aperture."""
    raw_values = re.split(r"[Xx]", raw_sizes)
    if len(raw_values) != 3 or any(_DECIMAL.fullmatch(value) is None for value in raw_values):
        raise UnsupportedFabricationFormat(f"invalid KiCad RotRect aperture parameters in {name}")
    width, height, angle = (float(value) for value in raw_values)
    if not all(math.isfinite(value) for value in (width, height, angle)):
        raise UnsupportedFabricationFormat(
            f"non-finite KiCad RotRect aperture parameters in {name}"
        )
    if width <= 0 or height <= 0:
        raise UnsupportedFabricationFormat(f"invalid KiCad RotRect dimensions in {name}")
    return width, height, angle % 180
