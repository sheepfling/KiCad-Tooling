"""Supported orientation transforms for source land apertures."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from .fabrication_contact_source import SourceComponentPad

_SourceLandShape = Literal["circle", "oval", "rect", "roundrect"]

_SUPPORTED_ROUNDRECT_ROTATION_PAIRS = frozenset(
    {
        (0, 0),
        (0, 45_000),
        (0, 90_000),
        (0, 180_000),
        (45_000, 45_000),
        (45_000, 90_000),
        (45_000, 135_000),
        (45_000, 180_000),
        (90_000, 90_000),
        (135_000, 135_000),
        (135_000, 180_000),
        (135_000, 225_000),
        (135_000, 270_000),
        (180_000, 180_000),
        (225_000, 225_000),
        (225_000, 270_000),
        (225_000, 315_000),
        (225_000, 0),
        (270_000, 0),
        (270_000, 45_000),
        (270_000, 90_000),
        (270_000, 135_000),
        (270_000, 180_000),
        (270_000, 225_000),
        (270_000, 270_000),
        (270_000, 300_000),
        (270_000, 287_500),
        (270_000, 315_000),
        (315_000, 315_000),
        (315_000, 0),
        (315_000, 45_000),
        (315_000, 90_000),
    }
)
_SUPPORTED_RECT_ROTATION_PAIRS = frozenset(
    {
        (0, 0),
        (0, 45_000),
        (0, 90_000),
        (0, 135_000),
        (90_000, 90_000),
        (180_000, 0),
        (45_000, 45_000),
        (45_000, 90_000),
        (45_000, 0),
        (45_000, 135_000),
        (135_000, 45_000),
        (135_000, 0),
        (135_000, 90_000),
        (135_000, 135_000),
    }
)
_SUPPORTED_OVAL_ROTATION_PAIRS = _SUPPORTED_RECT_ROTATION_PAIRS


@dataclass(frozen=True, slots=True)
class SourceLandApertureOrientation:
    """Gerber flash dimensions and angle supported for one source land."""

    size_x_nm: int
    size_y_nm: int
    rotation_mdeg: int


def source_land_aperture_orientation(
    pad: SourceComponentPad, shape: _SourceLandShape
) -> SourceLandApertureOrientation | None:
    """Return the exact bounded source-to-aperture transform, when known."""
    if pad.size_x_nm is None or pad.size_y_nm is None:
        return None

    size_x_nm, size_y_nm = pad.size_x_nm, pad.size_y_nm
    aperture_rotation_mdeg = 0
    if shape == "roundrect":
        pad_rotation_mdeg = pad.pad_rotation_mdeg
        rotation_pair = (pad_rotation_mdeg, pad.land_orientation_mdeg)
        if rotation_pair not in _SUPPORTED_ROUNDRECT_ROTATION_PAIRS:
            return None
        if pad_rotation_mdeg % 180_000 == 90_000:
            size_x_nm, size_y_nm = size_y_nm, size_x_nm
        elif pad_rotation_mdeg % 180_000 in {45_000, 135_000}:
            aperture_rotation_mdeg = pad_rotation_mdeg % 180_000
    elif shape in {"rect", "oval"}:
        land_rotation_mdeg = pad.land_rotation_mdeg % 180_000
        pad_rotation_mdeg = pad.pad_rotation_mdeg % 180_000
        supported_pairs = (
            _SUPPORTED_RECT_ROTATION_PAIRS if shape == "rect" else _SUPPORTED_OVAL_ROTATION_PAIRS
        )
        rotation_pair = (pad.pad_rotation_mdeg, pad.land_orientation_mdeg % 180_000)
        if rotation_pair not in supported_pairs or land_rotation_mdeg != rotation_pair[1]:
            return None
        if land_rotation_mdeg == 90_000 and pad_rotation_mdeg not in {45_000, 135_000}:
            size_x_nm, size_y_nm = size_y_nm, size_x_nm
        if pad_rotation_mdeg in {45_000, 135_000}:
            aperture_rotation_mdeg = pad_rotation_mdeg
    elif shape != "circle" and pad.land_rotation_mdeg not in {0, 90_000}:
        return None
    elif shape != "circle" and pad.land_rotation_mdeg == 90_000:
        size_x_nm, size_y_nm = size_y_nm, size_x_nm

    return SourceLandApertureOrientation(
        size_x_nm=size_x_nm,
        size_y_nm=size_y_nm,
        rotation_mdeg=aperture_rotation_mdeg,
    )
