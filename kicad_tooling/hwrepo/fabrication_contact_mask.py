"""Source-to-Gerber coverage checks for component-pad mask openings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .fabrication_artwork_models import GerberFeature, GerberLayer
from .fabrication_contact_source import SourceComponentPad

MaskLayer = Literal["F.Mask", "B.Mask"]
_COORDINATE_TOLERANCE_NM = 13
_SUPPORTED_PAD_SHAPES = {"circle", "oval", "rect", "roundrect"}


@dataclass(frozen=True, slots=True)
class SourceMaskOpeningRequirement:
    """One source pad center expected to be open on one solder-mask layer."""

    contact: str
    net: str | None
    x_nm: int
    y_nm: int
    layer: MaskLayer


@dataclass(frozen=True, slots=True)
class UnreviewedSourceMaskPad:
    """A pad whose explicit mask scope cannot be checked conservatively."""

    contact: str
    reason: str


@dataclass(frozen=True, slots=True)
class SourceMaskAssessment:
    """Supported opening checks and mask layers needed from fabrication output."""

    requirements: tuple[SourceMaskOpeningRequirement, ...]
    unreviewed: tuple[UnreviewedSourceMaskPad, ...]
    required_layers: tuple[MaskLayer, ...]


@dataclass(frozen=True, slots=True)
class MissingSourceMaskOpening:
    """One source pad center without a corresponding mask opening feature."""

    requirement: SourceMaskOpeningRequirement


def source_mask_assessment(pads: tuple[SourceComponentPad, ...]) -> SourceMaskAssessment:
    """Select explicit mask-layer pads with supported, nonnegative mask geometry."""
    requirements: list[SourceMaskOpeningRequirement] = []
    unreviewed: list[UnreviewedSourceMaskPad] = []
    required_layers: set[MaskLayer] = set()
    for pad in pads:
        contact = f"{pad.reference}-{pad.number}"
        if not pad.mask_layers_known:
            unreviewed.append(UnreviewedSourceMaskPad(contact, "mask_layers_unresolved"))
            continue
        if not pad.mask_layers:
            continue
        required_layers.update(pad.mask_layers)
        reason: str | None = None
        if pad.has_custom_padstack:
            reason = "custom_padstack"
        elif pad.pad_shape not in _SUPPORTED_PAD_SHAPES:
            reason = "unsupported_pad_shape"
        elif pad.solder_mask_margin_nm is not None and pad.solder_mask_margin_nm < 0:
            reason = "negative_mask_margin"
        if reason is not None:
            unreviewed.append(UnreviewedSourceMaskPad(contact, reason))
            continue
        requirements.extend(
            SourceMaskOpeningRequirement(contact, pad.net_name, pad.x_nm, -pad.y_nm, layer)
            for layer in pad.mask_layers
        )
    return SourceMaskAssessment(
        requirements=tuple(
            sorted(
                requirements,
                key=lambda item: (
                    item.contact.casefold(),
                    item.contact,
                    item.layer,
                    item.x_nm,
                    item.y_nm,
                ),
            )
        ),
        unreviewed=tuple(
            sorted(
                unreviewed, key=lambda item: (item.contact.casefold(), item.contact, item.reason)
            )
        ),
        required_layers=tuple(layer for layer in ("F.Mask", "B.Mask") if layer in required_layers),
    )


def missing_source_mask_openings(
    layers: tuple[GerberLayer, ...], requirements: tuple[SourceMaskOpeningRequirement, ...]
) -> tuple[MissingSourceMaskOpening, ...]:
    """Find source pad centers with no matching flash or filled region on mask output."""
    by_layer = {layer.layer.casefold(): layer for layer in layers}
    missing: list[MissingSourceMaskOpening] = []
    for requirement in requirements:
        layer = by_layer.get(requirement.layer.casefold())
        if layer is None or not any(
            _feature_contains_center(feature, requirement.x_nm, requirement.y_nm)
            for feature in layer.features
        ):
            missing.append(MissingSourceMaskOpening(requirement))
    return tuple(missing)


def _feature_contains_center(feature: GerberFeature, x_nm: int, y_nm: int) -> bool:
    if feature.kind == "flash":
        x, y = feature.points[0]
        return (
            abs(round(x * 1_000_000) - x_nm) <= _COORDINATE_TOLERANCE_NM
            and abs(round(y * 1_000_000) - y_nm) <= _COORDINATE_TOLERANCE_NM
        )
    if feature.kind == "region":
        return _point_in_region(x_nm, y_nm, feature.points)
    return False


def _point_in_region(x_nm: int, y_nm: int, points: tuple[tuple[float, float], ...]) -> bool:
    polygon = tuple((round(x * 1_000_000), round(y * 1_000_000)) for x, y in points)
    if len(polygon) < 3:
        return False
    inside = False
    for index, (start_x, start_y) in enumerate(polygon):
        end_x, end_y = polygon[(index + 1) % len(polygon)]
        cross = (x_nm - start_x) * (end_y - start_y) - (y_nm - start_y) * (end_x - start_x)
        if (
            cross == 0
            and min(start_x, end_x) <= x_nm <= max(start_x, end_x)
            and min(start_y, end_y) <= y_nm <= max(start_y, end_y)
        ):
            return True
        delta_y = end_y - start_y
        if delta_y and (start_y > y_nm) != (end_y > y_nm):
            left = (x_nm - start_x) * delta_y
            right = (end_x - start_x) * (y_nm - start_y)
            if (delta_y > 0 and left < right) or (delta_y < 0 and left > right):
                inside = not inside
    return inside
