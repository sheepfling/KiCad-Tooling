"""Partial source-to-Gerber signature checks for chamfered rectangular lands."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from .fabrication_artwork import GerberFeature, GerberLayer
from .fabrication_contact_land import GERBER_COORDINATE_QUANTIZATION_TOLERANCE_NM
from .fabrication_contact_source import SourceComponentPad, kicad_chamfer_length_nm
from .fabrication_gerber_regions import rotate_gerber_polygon

_NM_PER_MM = 1_000_000
_SurfaceLayer = Literal["top", "bottom"]
_CORNER_NAMES = frozenset({"top_left", "top_right", "bottom_left", "bottom_right"})
_ChamferedOutlineStatus = Literal["matched", "missing", "mismatched", "ambiguous"]


@dataclass(frozen=True, slots=True)
class ChamferedLandRequirement:
    """One simple chamfer signature that can be recognized in KiCad FreePoly."""

    contact: str
    net: str | None
    x_nm: int
    y_nm: int
    contact_layer: _SurfaceLayer
    size_x_nm: int
    size_y_nm: int
    chamfer_length_nm: int
    corners: tuple[str, ...]
    pad_rotation_mdeg: int = 0


@dataclass(frozen=True, slots=True)
class MissingChamferedLandFlash:
    """A source chamfer signature absent from a required outer copper layer."""

    requirement: ChamferedLandRequirement
    layers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ChamferedLandOutlineReview:
    """One supported source pad and its exact copper-aperture review state."""

    requirement: ChamferedLandRequirement
    status: _ChamferedOutlineStatus


def source_chamfered_land_requirements(
    pads: tuple[SourceComponentPad, ...],
) -> tuple[ChamferedLandRequirement, ...]:
    """Select only uncustomized, axis-aligned rectangular surface chamfers.

    Full source-to-outline geometry remains unreviewed. This signature check
    establishes only the source center, bounds, and selected straight chamfer
    edges represented by the FreePoly aperture.
    """
    requirements: list[ChamferedLandRequirement] = []
    for pad in pads:
        if pad.contact_layer == "top":
            contact_layer: _SurfaceLayer = "top"
        elif pad.contact_layer == "bottom":
            contact_layer = "bottom"
        else:
            continue
        if (
            pad.has_custom_padstack
            or pad.pad_shape != "rect"
            or pad.size_x_nm is None
            or pad.size_y_nm is None
            or pad.chamfer_ratio is None
            or not 0 < pad.chamfer_ratio < 0.5
            or not pad.chamfer_corners
            or not set(pad.chamfer_corners) <= _CORNER_NAMES
        ):
            continue
        chamfer_length_nm = kicad_chamfer_length_nm(pad.size_x_nm, pad.size_y_nm, pad.chamfer_ratio)
        if chamfer_length_nm <= 0:
            continue
        requirements.append(
            ChamferedLandRequirement(
                contact=f"{pad.reference}-{pad.number}",
                net=pad.net_name,
                x_nm=pad.x_nm,
                y_nm=-pad.y_nm,
                contact_layer=contact_layer,
                size_x_nm=pad.size_x_nm,
                size_y_nm=pad.size_y_nm,
                chamfer_length_nm=chamfer_length_nm,
                corners=tuple(sorted(pad.chamfer_corners)),
                pad_rotation_mdeg=pad.pad_rotation_mdeg,
            )
        )
    return tuple(
        sorted(
            requirements,
            key=lambda item: (
                item.contact.casefold(),
                item.net or "",
                item.x_nm,
                item.y_nm,
                item.contact_layer,
            ),
        )
    )


def missing_chamfered_land_flashes(
    layers: tuple[GerberLayer, ...],
    requirements: tuple[ChamferedLandRequirement, ...],
) -> tuple[MissingChamferedLandFlash, ...]:
    """Find missing center/bounds/chamfer-edge signatures on outer copper.

    Ambiguous source pads sharing a center on the same side are left to the
    existing unreviewed-geometry finding instead of assigning one aperture to
    multiple source contacts.
    """
    missing: list[MissingChamferedLandFlash] = []
    for review in review_chamfered_land_outlines(layers, requirements):
        if review.status == "missing":
            expected_layer = "F.Cu" if review.requirement.contact_layer == "top" else "B.Cu"
            missing.append(MissingChamferedLandFlash(review.requirement, (expected_layer,)))
    return tuple(missing)


def review_chamfered_land_outlines(
    layers: tuple[GerberLayer, ...],
    requirements: tuple[ChamferedLandRequirement, ...],
) -> tuple[ChamferedLandOutlineReview, ...]:
    """Classify unique chamfered source pads against native copper FreePoly outlines.

    Only the current bounded four-segment rounded-corner signature is accepted.
    A centered aperture with different geometry stays unreviewed; it is not
    mislabeled as a missing copper flash.
    """
    centers = Counter((item.contact_layer, item.x_nm, item.y_nm) for item in requirements)
    layer_by_name = {layer.layer: layer for layer in layers}
    reviews: list[ChamferedLandOutlineReview] = []
    for requirement in requirements:
        key = (requirement.contact_layer, requirement.x_nm, requirement.y_nm)
        if centers[key] != 1:
            reviews.append(ChamferedLandOutlineReview(requirement, "ambiguous"))
            continue

        layer_name = "F.Cu" if requirement.contact_layer == "top" else "B.Cu"
        layer = layer_by_name.get(layer_name)
        if layer is None:
            reviews.append(ChamferedLandOutlineReview(requirement, "missing"))
            continue

        centered = tuple(
            feature
            for feature in layer.features
            if feature.kind == "flash"
            and len(feature.points) == 1
            and _point_matches(requirement, feature.points[0])
        )
        if not centered:
            status: _ChamferedOutlineStatus = "missing"
        elif len(centered) != 1:
            status = "ambiguous"
        elif _feature_matches(requirement, centered[0]):
            status = "matched"
        else:
            status = "mismatched"
        reviews.append(ChamferedLandOutlineReview(requirement, status))
    return tuple(reviews)


def _feature_matches(requirement: ChamferedLandRequirement, feature: GerberFeature) -> bool:
    if feature.kind != "flash" or feature.aperture is None or feature.aperture[0] != "FP":
        return False
    if len(feature.points) != 1:
        return False
    if not _point_matches(requirement, feature.points[0]):
        return False

    coordinates = feature.aperture[1]
    if len(coordinates) < 8 or len(coordinates) % 2:
        return False
    points: tuple[tuple[float, float], ...] = tuple(
        (coordinates[index], coordinates[index + 1]) for index in range(0, len(coordinates), 2)
    )
    if any(not math.isfinite(value) for point in points for value in point):
        return False
    return _same_closed_outline(points, _expected_chamfered_outline(requirement))


def _point_matches(requirement: ChamferedLandRequirement, point: tuple[float, float]) -> bool:
    tolerance = GERBER_COORDINATE_QUANTIZATION_TOLERANCE_NM
    x_nm, y_nm = (value * _NM_PER_MM for value in point)
    return abs(x_nm - requirement.x_nm) <= tolerance and abs(y_nm - requirement.y_nm) <= tolerance


def _expected_chamfered_outline(
    requirement: ChamferedLandRequirement,
) -> tuple[tuple[float, float], ...]:
    """Build the bounded outline and apply the source pad's aperture rotation."""
    half_x, half_y = requirement.size_x_nm // 2, requirement.size_y_nm // 2
    radius = requirement.chamfer_length_nm
    corners = set(requirement.corners)
    points: list[tuple[int, int]] = []
    for name, center, start_angle in (
        ("top_left", (-half_x + radius, half_y - radius), 180),
        ("top_right", (half_x - radius, half_y - radius), 90),
        ("bottom_right", (half_x - radius, -half_y + radius), 0),
        ("bottom_left", (-half_x + radius, -half_y + radius), -90),
    ):
        if name in corners:
            points.extend(_chamfer_endpoints(name, half_x, half_y, radius))
            continue
        points.extend(
            _rounded_corner_points(center, radius, start_angle - step * 22.5) for step in range(5)
        )
    closed = (*points, points[0])
    return rotate_gerber_polygon(closed, requirement.pad_rotation_mdeg / 1000)


def _rounded_corner_points(
    center: tuple[int, int], radius: int, angle_degrees: float
) -> tuple[int, int]:
    radians = math.radians(angle_degrees)
    return (
        _round_native_coordinate(center[0] + radius * math.cos(radians)),
        _round_native_coordinate(center[1] + radius * math.sin(radians)),
    )


def _chamfer_endpoints(
    corner: str, half_x: int, half_y: int, length: int
) -> tuple[tuple[int, int], tuple[int, int]]:
    return {
        "top_left": ((-half_x, half_y - length), (-half_x + length, half_y)),
        "top_right": ((half_x - length, half_y), (half_x, half_y - length)),
        "bottom_right": ((half_x, -half_y + length), (half_x - length, -half_y)),
        "bottom_left": ((-half_x + length, -half_y), (-half_x, -half_y + length)),
    }[corner]


def _round_native_coordinate(value: float) -> int:
    return math.floor(value + 0.5) if value >= 0 else math.ceil(value - 0.5)


def _same_closed_outline(
    observed: tuple[tuple[float, float], ...], expected: tuple[tuple[float, float], ...]
) -> bool:
    tolerance = GERBER_COORDINATE_QUANTIZATION_TOLERANCE_NM
    if len(observed) < 4 or len(expected) < 4:
        return False
    observed_nm = tuple((x * _NM_PER_MM, y * _NM_PER_MM) for x, y in observed)
    if any(
        abs(first - second) > tolerance
        for first, second in zip(observed_nm[0], observed_nm[-1], strict=True)
    ):
        return False
    observed_open = observed_nm[:-1]
    expected_open = expected[:-1]
    if len(observed_open) != len(expected_open):
        return False

    def close(left: tuple[float, float], right: tuple[float, float]) -> bool:
        return all(
            abs(first - second) <= tolerance for first, second in zip(left, right, strict=True)
        )

    count = len(expected_open)
    return any(
        all(
            close(observed_open[(offset + direction * index) % count], expected_open[index])
            for index in range(count)
        )
        for direction in (1, -1)
        for offset in range(count)
    )
