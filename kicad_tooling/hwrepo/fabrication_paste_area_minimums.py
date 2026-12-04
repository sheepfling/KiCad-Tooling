"""Compare supported paste openings with project-authored minimum areas."""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

from .fabrication_artwork_models import GerberFeature, GerberLayer
from .fabrication_connectivity_models import FabricationPasteApertureMinimum
from .fabrication_contact_aperture_geometry import feature_contains_center
from .fabrication_contact_source import (
    SourceComponentPad,
    kicad_chamfer_length_nm,
    kicad_roundrect_radius_nm,
)
from .fabrication_oval_geometry import rotated_oval_bounds
from .fabrication_rectangle_geometry import rotated_rectangle_bounds


@dataclass(frozen=True, slots=True)
class PasteApertureAreaObservation:
    """One exact pad requirement and either its measured ratio or review gap."""

    requirement: FabricationPasteApertureMinimum
    source_shape: str | None
    source_area_mm2: float | None
    aperture_area_mm2: float | None
    observed_area_ratio: float | None
    unreviewed_reason: str | None = None


def assess_paste_aperture_minimums(
    layers: tuple[GerberLayer, ...],
    pads: tuple[SourceComponentPad, ...],
    minimums: tuple[FabricationPasteApertureMinimum, ...],
) -> tuple[PasteApertureAreaObservation, ...]:
    """Measure one unambiguous centered aperture for each authored minimum."""
    by_layer = {layer.layer.casefold(): layer for layer in layers}
    by_pad: dict[tuple[str, str], list[SourceComponentPad]] = {}
    for pad in pads:
        by_pad.setdefault((pad.reference.casefold(), pad.number.casefold()), []).append(pad)

    observations: list[PasteApertureAreaObservation] = []
    for requirement in minimums:
        matches = by_pad.get((requirement.reference.casefold(), requirement.pad.casefold()), [])
        if len(matches) != 1:
            observations.append(_unreviewed(requirement, "source_pad_missing_or_ambiguous"))
            continue
        pad = matches[0]
        if not pad.paste_layers_known or requirement.layer not in pad.paste_layers:
            observations.append(_unreviewed(requirement, "source_paste_layer_mismatch"))
            continue
        if pad.has_custom_padstack:
            observations.append(_unreviewed(requirement, "custom_padstack"))
            continue
        if pad.chamfer_corners and not _supports_chamfered_rectangle(pad):
            observations.append(_unreviewed(requirement, "unsupported_source_chamfered_pad"))
            continue
        if pad.pad_shape == "roundrect" and pad.roundrect_rratio is None:
            observations.append(_unreviewed(requirement, "unsupported_source_roundrect_ratio"))
            continue
        source_area = _source_pad_area_mm2(pad)
        if source_area is None:
            observations.append(_unreviewed(requirement, "unsupported_source_pad_shape"))
            continue
        source_shape = "chamfered_rect" if pad.chamfer_corners else pad.pad_shape
        layer = by_layer.get(requirement.layer.casefold())
        if layer is None:
            observations.append(_unreviewed(requirement, "paste_gerber_missing"))
            continue
        matching_features = tuple(
            feature
            for feature in layer.features
            if feature_contains_center(feature, pad.x_nm, -pad.y_nm)
        )
        if not matching_features:
            if any(_feature_intersects_pad(feature, pad) for feature in layer.features):
                observations.append(_unreviewed(requirement, "offset_or_segmented_apertures"))
                continue
            observations.append(
                PasteApertureAreaObservation(
                    requirement=requirement,
                    source_shape=source_shape,
                    source_area_mm2=source_area,
                    aperture_area_mm2=0.0,
                    observed_area_ratio=0.0,
                )
            )
            continue
        if len(matching_features) != 1:
            observations.append(_unreviewed(requirement, "multiple_centered_apertures"))
            continue
        centered_feature = matching_features[0]
        if any(
            feature is not centered_feature and _feature_intersects_pad(feature, pad)
            for feature in layer.features
        ):
            observations.append(_unreviewed(requirement, "offset_or_segmented_apertures"))
            continue
        aperture_area = _feature_area_mm2(centered_feature)
        if aperture_area is None:
            observations.append(_unreviewed(requirement, "unsupported_aperture_geometry"))
            continue
        observations.append(
            PasteApertureAreaObservation(
                requirement=requirement,
                source_shape=source_shape,
                source_area_mm2=source_area,
                aperture_area_mm2=aperture_area,
                observed_area_ratio=aperture_area / source_area,
            )
        )
    return tuple(observations)


def _feature_intersects_pad(feature: GerberFeature, pad: SourceComponentPad) -> bool:
    """Conservatively detect nearby output before treating a missing center as zero area."""
    bounds = _feature_bounds_mm(feature)
    if bounds is None:
        return True

    x_center = pad.x_nm / 1_000_000
    y_center = -pad.y_nm / 1_000_000
    width = (pad.size_x_nm or 0) / 1_000_000
    height = (pad.size_y_nm or 0) / 1_000_000
    if width <= 0 or height <= 0:
        return True
    angle = math.radians(pad.land_rotation_mdeg / 1000)
    cosine, sine = abs(math.cos(angle)), abs(math.sin(angle))
    half_width = (width * cosine + height * sine) / 2
    half_height = (width * sine + height * cosine) / 2
    epsilon_mm = 13 / 1_000_000
    pad_bounds = (
        x_center - half_width - epsilon_mm,
        y_center - half_height - epsilon_mm,
        x_center + half_width + epsilon_mm,
        y_center + half_height + epsilon_mm,
    )
    left, bottom, right, top = bounds
    return not (
        right < pad_bounds[0]
        or left > pad_bounds[2]
        or top < pad_bounds[1]
        or bottom > pad_bounds[3]
    )


def _feature_bounds_mm(
    feature: GerberFeature,
) -> tuple[float, float, float, float] | None:
    """Return a conservative axis-aligned bound, or None for unknown geometry."""
    if not feature.points:
        return None
    xs = tuple(point[0] for point in feature.points)
    ys = tuple(point[1] for point in feature.points)
    expansion = 0.0
    if feature.kind == "flash":
        if feature.aperture is None:
            return None
        shape, sizes = feature.aperture
        if shape == "C" and len(sizes) == 1:
            expansion = sizes[0] / 2
        elif shape in {"R", "O"} and len(sizes) == 2:
            expansion = max(sizes) / 2
        elif shape == "R" and len(sizes) == 3:
            return rotated_rectangle_bounds(feature.points[0], sizes[0], sizes[1], sizes[2])
        elif shape == "O" and len(sizes) == 3:
            return rotated_oval_bounds(feature.points[0], sizes[0], sizes[1], sizes[2])
        elif shape == "RR" and len(sizes) in {3, 4}:
            if len(feature.points) != 1:
                return None
            center_x, center_y = feature.points[0]
            angle = math.radians(sizes[3] if len(sizes) == 4 else 0.0)
            half_width = (abs(sizes[0] * math.cos(angle)) + abs(sizes[1] * math.sin(angle))) / 2
            half_height = (abs(sizes[0] * math.sin(angle)) + abs(sizes[1] * math.cos(angle))) / 2
            return (
                center_x - half_width,
                center_y - half_height,
                center_x + half_width,
                center_y + half_height,
            )
        elif shape == "P" and len(sizes) in {2, 3}:
            expansion = sizes[0] / 2
        elif shape == "FP" and len(sizes) >= 8 and len(sizes) % 2 == 0:
            if len(feature.points) != 1:
                return None
            center_x, center_y = feature.points[0]
            local_xs, local_ys = sizes[::2], sizes[1::2]
            return (
                center_x + min(local_xs),
                center_y + min(local_ys),
                center_x + max(local_xs),
                center_y + max(local_ys),
            )
        else:
            return None
    elif feature.kind == "stroke":
        if feature.width_mm < 0:
            return None
        expansion = feature.width_mm / 2
    elif feature.kind != "region":
        return None
    return min(xs) - expansion, min(ys) - expansion, max(xs) + expansion, max(ys) + expansion


def _unreviewed(
    requirement: FabricationPasteApertureMinimum, reason: str
) -> PasteApertureAreaObservation:
    return PasteApertureAreaObservation(
        requirement=requirement,
        source_shape=None,
        source_area_mm2=None,
        aperture_area_mm2=None,
        observed_area_ratio=None,
        unreviewed_reason=reason,
    )


def _source_pad_area_mm2(pad: SourceComponentPad) -> float | None:
    if pad.size_x_nm is None or pad.size_y_nm is None or not pad.pad_shape:
        return None
    x_mm, y_mm = pad.size_x_nm / 1_000_000, pad.size_y_nm / 1_000_000
    if pad.pad_shape == "rect":
        area_mm2 = x_mm * y_mm
        if pad.chamfer_corners:
            if not _supports_chamfered_rectangle(pad):
                return None
            assert pad.chamfer_ratio is not None
            corner_length_mm = (
                kicad_chamfer_length_nm(pad.size_x_nm, pad.size_y_nm, pad.chamfer_ratio) / 1_000_000
            )
            corner_area_mm2 = corner_length_mm**2
            chamfered = len(pad.chamfer_corners)
            rounded = 4 - chamfered
            # KiCad rounds the unchamfered corners using the same corner length.
            area_mm2 -= corner_area_mm2 * (chamfered / 2 + rounded * (1 - math.pi / 4))
        return area_mm2 if area_mm2 > 0 else None
    if pad.pad_shape == "circle" and pad.size_x_nm == pad.size_y_nm:
        return math.pi * x_mm * x_mm / 4
    if pad.pad_shape == "oval":
        short, long = sorted((x_mm, y_mm))
        return (long - short) * short + math.pi * short * short / 4
    if pad.pad_shape == "roundrect" and pad.roundrect_rratio is not None:
        assert pad.size_x_nm is not None and pad.size_y_nm is not None
        radius = (
            kicad_roundrect_radius_nm(pad.size_x_nm, pad.size_y_nm, pad.roundrect_rratio)
            / 1_000_000
        )
        return x_mm * y_mm - (4 - math.pi) * radius * radius
    return None


def _feature_area_mm2(feature: GerberFeature) -> float | None:
    if feature.kind == "region":
        return _polygon_area_mm2(feature.points)
    if feature.kind != "flash" or feature.aperture is None:
        return None
    shape, sizes = feature.aperture
    if shape == "C" and len(sizes) == 1:
        return math.pi * sizes[0] * sizes[0] / 4
    if shape == "R" and len(sizes) in {2, 3}:
        return sizes[0] * sizes[1]
    if shape == "O" and len(sizes) in {2, 3}:
        short, long = sorted(sizes[:2])
        return (long - short) * short + math.pi * short * short / 4
    if shape == "P" and len(sizes) in {2, 3}:
        diameter, vertices = sizes[:2]
        if vertices.is_integer() and 3 <= vertices <= 12:
            return vertices * diameter * diameter * math.sin(2 * math.pi / vertices) / 8
    if shape == "RR" and len(sizes) in {3, 4}:
        width, height, radius = sizes[:3]
        return width * height - (4 - math.pi) * radius * radius
    if shape == "FP" and len(sizes) >= 8 and len(sizes) % 2 == 0:
        return _polygon_area_mm2(tuple(zip(sizes[::2], sizes[1::2], strict=True)))
    return None


def _supports_chamfered_rectangle(pad: SourceComponentPad) -> bool:
    """Return whether the source gives a bounded rounded/chamfered rectangle."""
    return (
        pad.pad_shape == "rect"
        and pad.size_x_nm is not None
        and pad.size_x_nm > 0
        and pad.size_y_nm is not None
        and pad.size_y_nm > 0
        and pad.chamfer_ratio is not None
        and math.isfinite(pad.chamfer_ratio)
        and 0 <= pad.chamfer_ratio < 0.5
        and bool(pad.chamfer_corners)
        and set(pad.chamfer_corners) <= {"top_left", "top_right", "bottom_left", "bottom_right"}
        and len(set(pad.chamfer_corners)) == len(pad.chamfer_corners)
    )


def _polygon_area_mm2(points: tuple[tuple[float, float], ...]) -> float | None:
    if len(points) < 4 or points[0] != points[-1]:
        return None
    twice_area = sum(
        start_x * end_y - end_x * start_y for (start_x, start_y), (end_x, end_y) in pairwise(points)
    )
    area = abs(twice_area) / 2
    return area if area > 0 else None
