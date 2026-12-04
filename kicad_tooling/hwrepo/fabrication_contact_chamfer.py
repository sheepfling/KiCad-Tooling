"""Partial source-to-Gerber signature checks for chamfered rectangular lands."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

from .fabrication_artwork import GerberFeature, GerberLayer
from .fabrication_contact_land import GERBER_COORDINATE_QUANTIZATION_TOLERANCE_NM
from .fabrication_contact_source import SourceComponentPad, kicad_chamfer_length_nm

_NM_PER_MM = 1_000_000
_SurfaceLayer = Literal["top", "bottom"]
_CORNER_NAMES = frozenset({"top_left", "top_right", "bottom_left", "bottom_right"})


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


@dataclass(frozen=True, slots=True)
class MissingChamferedLandFlash:
    """A source chamfer signature absent from a required outer copper layer."""

    requirement: ChamferedLandRequirement
    layers: tuple[str, ...]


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
            or pad.land_rotation_mdeg != 0
            or pad.land_orientation_mdeg != 0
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
    centers = Counter((item.contact_layer, item.x_nm, item.y_nm) for item in requirements)
    missing: list[MissingChamferedLandFlash] = []
    for requirement in requirements:
        center_key = (requirement.contact_layer, requirement.x_nm, requirement.y_nm)
        if centers[center_key] != 1:
            continue
        missing_layers: list[str] = []
        expected_layer = "F.Cu" if requirement.contact_layer == "top" else "B.Cu"
        for layer in layers:
            if layer.layer != expected_layer:
                continue
            if not any(_feature_matches(requirement, feature) for feature in layer.features):
                missing_layers.append(layer.layer)
        if missing_layers:
            missing.append(MissingChamferedLandFlash(requirement, tuple(missing_layers)))
    return tuple(missing)


def _feature_matches(requirement: ChamferedLandRequirement, feature: GerberFeature) -> bool:
    if feature.kind != "flash" or feature.aperture is None or feature.aperture[0] != "FP":
        return False
    if len(feature.points) != 1:
        return False
    x_nm, y_nm = (value * _NM_PER_MM for value in feature.points[0])
    tolerance = GERBER_COORDINATE_QUANTIZATION_TOLERANCE_NM
    if abs(x_nm - requirement.x_nm) > tolerance or abs(y_nm - requirement.y_nm) > tolerance:
        return False

    coordinates = feature.aperture[1]
    if len(coordinates) < 8 or len(coordinates) % 2:
        return False
    points: tuple[tuple[float, float], ...] = tuple(
        (coordinates[index], coordinates[index + 1]) for index in range(0, len(coordinates), 2)
    )
    if any(not math.isfinite(value) for point in points for value in point):
        return False
    xs, ys = tuple(point[0] for point in points), tuple(point[1] for point in points)
    expected = (
        (-requirement.size_x_nm / 2, requirement.size_x_nm / 2),
        (-requirement.size_y_nm / 2, requirement.size_y_nm / 2),
    )
    observed = (
        (min(xs) * _NM_PER_MM, max(xs) * _NM_PER_MM),
        (min(ys) * _NM_PER_MM, max(ys) * _NM_PER_MM),
    )
    if any(
        abs(actual - target) > tolerance
        for actual_bounds, target_bounds in zip(observed, expected, strict=True)
        for actual, target in zip(actual_bounds, target_bounds, strict=True)
    ):
        return False

    expected_segments = _expected_chamfer_segments(requirement)
    edges = tuple(pairwise(points))
    return all(
        any(_same_segment(edge, expected_edge, tolerance) for edge in edges)
        for expected_edge in expected_segments
    )


def _expected_chamfer_segments(
    requirement: ChamferedLandRequirement,
) -> tuple[tuple[tuple[float, float], tuple[float, float]], ...]:
    half_x = requirement.size_x_nm / 2
    half_y = requirement.size_y_nm / 2
    length = requirement.chamfer_length_nm
    segments = {
        "top_left": ((-half_x, half_y - length), (-half_x + length, half_y)),
        "top_right": ((half_x - length, half_y), (half_x, half_y - length)),
        "bottom_left": ((-half_x, -half_y + length), (-half_x + length, -half_y)),
        "bottom_right": ((half_x, -half_y + length), (half_x - length, -half_y)),
    }
    return tuple(segments[corner] for corner in requirement.corners)


def _same_segment(
    observed: tuple[tuple[float, float], tuple[float, float]],
    expected: tuple[tuple[float, float], tuple[float, float]],
    tolerance_nm: int,
) -> bool:
    observed_nm: tuple[tuple[float, float], tuple[float, float]] = (
        (observed[0][0] * _NM_PER_MM, observed[0][1] * _NM_PER_MM),
        (observed[1][0] * _NM_PER_MM, observed[1][1] * _NM_PER_MM),
    )

    def same_point(left: tuple[float, float], right: tuple[float, float]) -> bool:
        return all(
            abs(first - second) <= tolerance_nm for first, second in zip(left, right, strict=True)
        )

    return (
        same_point(observed_nm[0], expected[0]) and same_point(observed_nm[1], expected[1])
    ) or (same_point(observed_nm[0], expected[1]) and same_point(observed_nm[1], expected[0]))
