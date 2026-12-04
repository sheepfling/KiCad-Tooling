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
    """Return width, height, and corner radius for one unrotated KiCad aperture."""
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
    xs = tuple(coordinates[::2])
    ys = tuple(coordinates[1::2])
    unique_xs, unique_ys = tuple(sorted(set(xs))), tuple(sorted(set(ys)))
    if (
        len(unique_xs) != 2
        or len(unique_ys) != 2
        or set(zip(xs, ys, strict=True))
        != {
            (unique_xs[0], unique_ys[0]),
            (unique_xs[0], unique_ys[1]),
            (unique_xs[1], unique_ys[0]),
            (unique_xs[1], unique_ys[1]),
        }
    ):
        raise UnsupportedFabricationFormat(
            f"unsupported KiCad RoundRect aperture corner coordinates in {name}"
        )
    width = unique_xs[1] - unique_xs[0] + 2 * radius
    height = unique_ys[1] - unique_ys[0] + 2 * radius
    if width <= 0 or height <= 0 or radius > min(width, height) / 2:
        raise UnsupportedFabricationFormat(f"invalid KiCad RoundRect aperture dimensions in {name}")
    return width, height, radius
