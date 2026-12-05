"""Supported orientation transforms for source land apertures."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from .fabrication_contact_source import SourceComponentPad

_SourceLandShape = Literal["circle", "oval", "rect", "roundrect"]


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
    if shape in {"roundrect", "rect", "oval"}:
        local_rotation_mdeg = pad.pad_rotation_mdeg % 180_000
        if local_rotation_mdeg == 90_000:
            size_x_nm, size_y_nm = size_y_nm, size_x_nm
        else:
            aperture_rotation_mdeg = local_rotation_mdeg
    elif shape != "circle" and pad.land_rotation_mdeg not in {0, 90_000}:
        return None
    elif shape != "circle" and pad.land_rotation_mdeg == 90_000:
        size_x_nm, size_y_nm = size_y_nm, size_x_nm

    return SourceLandApertureOrientation(
        size_x_nm=size_x_nm,
        size_y_nm=size_y_nm,
        rotation_mdeg=aperture_rotation_mdeg,
    )
