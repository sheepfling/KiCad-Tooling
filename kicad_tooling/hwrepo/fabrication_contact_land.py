"""Source-bound checks for standard component and via land flashes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from .fabrication_artwork import GerberFeature, GerberLayer
from .fabrication_contact_source import SourceComponentPad, kicad_roundrect_radius_nm
from .fabrication_via_binding import SourceVia

if TYPE_CHECKING:
    from .fabrication_connectivity_raster import PadAssignment

_NM_PER_MM = 1_000_000
GERBER_COORDINATE_QUANTIZATION_TOLERANCE_NM = 13
_BUCKET_NM = 26
_SourceLandShape = Literal["circle", "oval", "rect", "roundrect"]
_ApertureShape = Literal["C", "O", "R", "RR"]
_LandCoverageReviewReason = Literal[
    "custom_padstack",
    "unsupported_chamfered_pad",
    "unsupported_pad_shape",
    "unsupported_roundrect_ratio",
    "missing_dimensions",
    "circular_dimensions_mismatch",
    "unsupported_rotation",
]
_LandFlashKey = tuple[_ApertureShape, int, int, int, int, int]
_LandFlashPoint = tuple[int, int, int, int, int, int]
_SUPPORTED_ROUNDRECT_ROTATION_PAIRS = frozenset(
    {
        (0, 0),
        (0, 45_000),
        (0, 90_000),
        (0, 180_000),
        (45_000, 45_000),
        (90_000, 90_000),
        (180_000, 180_000),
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
class SourceLandRequirement:
    """A source-mapped standard land expected on its assigned copper layer(s)."""

    contact: str
    net: str | None
    x_nm: int
    y_nm: int
    shape: _SourceLandShape
    size_x_nm: int
    size_y_nm: int
    contact_layer: Literal["top", "bottom", "through"] = "through"
    roundrect_radius_nm: int = 0
    aperture_rotation_mdeg: int = 0


@dataclass(frozen=True, slots=True)
class MissingSourceLandFlashes:
    """One source contact whose expected shaped flash is absent on some layers."""

    requirement: SourceLandRequirement
    layers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class UnreviewedSourceLandGeometry:
    """A copper contact whose source land geometry is outside the matcher."""

    contact: str
    net: str | None
    x_nm: int
    y_nm: int
    contact_layer: Literal["top", "bottom", "through"]
    pad_shape: str | None
    size_x_nm: int | None
    size_y_nm: int | None
    rotation_mdeg: int
    reason: _LandCoverageReviewReason


@dataclass(frozen=True, slots=True)
class SourceLandAssessment:
    """Supported flash requirements and source contacts needing geometry review."""

    requirements: tuple[SourceLandRequirement, ...]
    unreviewed: tuple[UnreviewedSourceLandGeometry, ...]


def source_land_assessment(
    source_pads: tuple[SourceComponentPad, ...], source_vias: tuple[SourceVia, ...]
) -> SourceLandAssessment:
    """Separate supported flash checks from eligible contacts needing review.

    Gerber standard apertures preserve quarter-turn changes by swapping their
    dimensions. Bounded KiCad output also preserves the tested pad-local
    45-degree aperture rotation for RoundRect, RotRect, and HorizOval. For
    explicitly supported combined rectangular and oval rotations, that macro
    keeps the source dimensions even when the combined land orientation is a
    quarter turn. Exact native exports show that footprint-only 45- and
    135-degree placements leave standard rectangular and oval apertures
    axis-aligned. Other source rotations remain unreviewed.
    Surface-mount lands apply only to their outer copper layer; plated through
    pads and vias apply to the complete copper stack.
    """
    requirements: list[SourceLandRequirement] = []
    unreviewed: list[UnreviewedSourceLandGeometry] = []
    for pad in source_pads:
        if pad.contact_layer not in {"top", "bottom", "through"} or (
            pad.contact_layer == "through" and pad.drill_plating != "plated"
        ):
            continue
        shape = _source_land_shape(pad.pad_shape)
        reason = _land_coverage_review_reason(pad, shape)
        if reason is not None:
            unreviewed.append(
                UnreviewedSourceLandGeometry(
                    contact=f"{pad.reference}-{pad.number}",
                    net=pad.net_name,
                    x_nm=pad.x_nm,
                    y_nm=-pad.y_nm,
                    contact_layer=pad.contact_layer,
                    pad_shape=pad.pad_shape,
                    size_x_nm=pad.size_x_nm,
                    size_y_nm=pad.size_y_nm,
                    rotation_mdeg=pad.land_rotation_mdeg,
                    reason=reason,
                )
            )
            continue
        assert shape is not None and pad.size_x_nm is not None and pad.size_y_nm is not None
        size_x_nm, size_y_nm = pad.size_x_nm, pad.size_y_nm
        aperture_rotation_mdeg = 0
        if shape == "roundrect":
            pad_rotation_mdeg = pad.pad_rotation_mdeg % 180_000
            if pad_rotation_mdeg == 90_000:
                size_x_nm, size_y_nm = size_y_nm, size_x_nm
            elif pad_rotation_mdeg == 45_000:
                aperture_rotation_mdeg = pad_rotation_mdeg
        elif shape == "rect" or shape == "oval":
            land_rotation_mdeg = pad.land_rotation_mdeg % 180_000
            pad_rotation_mdeg = pad.pad_rotation_mdeg % 180_000
            if land_rotation_mdeg == 90_000 and pad_rotation_mdeg not in {45_000, 135_000}:
                size_x_nm, size_y_nm = size_y_nm, size_x_nm
            if pad_rotation_mdeg in {45_000, 135_000}:
                aperture_rotation_mdeg = pad_rotation_mdeg
        elif shape != "circle" and pad.land_rotation_mdeg == 90_000:
            size_x_nm, size_y_nm = size_y_nm, size_x_nm
        roundrect_radius_nm = (
            kicad_roundrect_radius_nm(size_x_nm, size_y_nm, pad.roundrect_rratio)
            if shape == "roundrect" and pad.roundrect_rratio is not None
            else 0
        )
        requirements.append(
            SourceLandRequirement(
                contact=f"{pad.reference}-{pad.number}",
                net=pad.net_name,
                x_nm=pad.x_nm,
                y_nm=-pad.y_nm,
                shape=shape,
                size_x_nm=size_x_nm,
                size_y_nm=size_y_nm,
                contact_layer=pad.contact_layer,
                roundrect_radius_nm=roundrect_radius_nm,
                aperture_rotation_mdeg=aperture_rotation_mdeg,
            )
        )
    requirements.extend(
        SourceLandRequirement(
            contact="VIA-via",
            net=via.net_name,
            x_nm=via.x_nm,
            y_nm=-via.y_nm,
            shape="circle",
            size_x_nm=via.copper_diameter_nm,
            size_y_nm=via.copper_diameter_nm,
            contact_layer="through",
        )
        for via in source_vias
        if via.copper_diameter_nm is not None
    )
    ordered_requirements = tuple(
        sorted(
            requirements,
            key=lambda item: (
                item.contact.casefold(),
                item.net or "",
                item.x_nm,
                item.y_nm,
                item.contact_layer,
                item.shape,
                item.size_x_nm,
                item.size_y_nm,
                item.aperture_rotation_mdeg,
            ),
        )
    )
    ordered_unreviewed = tuple(
        sorted(
            unreviewed,
            key=lambda item: (
                item.contact.casefold(),
                item.net or "",
                item.x_nm,
                item.y_nm,
                item.reason,
            ),
        )
    )
    return SourceLandAssessment(ordered_requirements, ordered_unreviewed)


def source_land_requirements(
    source_pads: tuple[SourceComponentPad, ...], source_vias: tuple[SourceVia, ...]
) -> tuple[SourceLandRequirement, ...]:
    """Return supported source flash requirements for compatibility callers."""
    return source_land_assessment(source_pads, source_vias).requirements


def _land_coverage_review_reason(
    pad: SourceComponentPad, shape: _SourceLandShape | None
) -> _LandCoverageReviewReason | None:
    if pad.has_custom_padstack:
        return "custom_padstack"
    if pad.chamfer_corners:
        return "unsupported_chamfered_pad"
    if shape is None:
        return "unsupported_pad_shape"
    if pad.pad_shape == "roundrect" and pad.roundrect_rratio is None:
        return "unsupported_roundrect_ratio"
    if pad.size_x_nm is None or pad.size_y_nm is None:
        return "missing_dimensions"
    if shape == "circle" and pad.size_x_nm != pad.size_y_nm:
        return "circular_dimensions_mismatch"
    if shape == "roundrect":
        rotation_pair = (pad.pad_rotation_mdeg, pad.land_orientation_mdeg)
        if rotation_pair not in _SUPPORTED_ROUNDRECT_ROTATION_PAIRS:
            return "unsupported_rotation"
    elif shape == "rect":
        rotation_pair = (pad.pad_rotation_mdeg, pad.land_orientation_mdeg % 180_000)
        if (
            rotation_pair not in _SUPPORTED_RECT_ROTATION_PAIRS
            or pad.land_rotation_mdeg % 180_000 != rotation_pair[1]
        ):
            return "unsupported_rotation"
    elif shape == "oval":
        rotation_pair = (pad.pad_rotation_mdeg, pad.land_orientation_mdeg % 180_000)
        if (
            rotation_pair not in _SUPPORTED_OVAL_ROTATION_PAIRS
            or pad.land_rotation_mdeg % 180_000 != rotation_pair[1]
        ):
            return "unsupported_rotation"
    elif shape != "circle" and pad.land_rotation_mdeg not in {0, 90_000}:
        return "unsupported_rotation"
    return None


def missing_source_land_flashes(
    layers: tuple[GerberLayer, ...],
    requirements: tuple[SourceLandRequirement, ...],
) -> tuple[MissingSourceLandFlashes, ...]:
    """Find source-shaped D03 flashes missing from required source copper layers.

    The accepted Gerber coordinate format has six decimal places. This allows
    half of one six-decimal inch unit (12.7 nm), rounded up, when matching
    coordinates and aperture dimensions to integer-nanometer source geometry.
    """
    unmatched: list[tuple[SourceLandRequirement, list[str]]] = [
        (requirement, []) for requirement in requirements
    ]
    for layer in layers:
        available = _land_flash_index(layer.features)
        for requirement, missing in unmatched:
            if not _requirement_applies_to_layer(requirement, layer.layer):
                continue
            match = _take_matching_flash(available, requirement)
            if match is None:
                missing.append(layer.layer)
    return tuple(
        MissingSourceLandFlashes(requirement, tuple(missing))
        for requirement, missing in unmatched
        if missing
    )


def _requirement_applies_to_layer(requirement: SourceLandRequirement, layer: str) -> bool:
    if requirement.contact_layer == "through":
        return True
    expected = "f.cu" if requirement.contact_layer == "top" else "b.cu"
    return layer.casefold() == expected


def raster_visible_missing_layers(
    missing: MissingSourceLandFlashes,
    assignments: tuple[PadAssignment, ...],
) -> tuple[str, ...]:
    """Keep this finding where raster copper presence would mask a missing land.

    A completely absent contact-layer land remains covered by the existing
    per-layer copper finding. This rule adds a finding where other artwork at
    the contact makes raster connectivity consider the source land present.
    """
    requirement = missing.requirement
    return raster_visible_missing_contact_layers(
        requirement.contact,
        requirement.net,
        requirement.x_nm,
        requirement.y_nm,
        missing.layers,
        assignments,
    )


def raster_visible_missing_contact_layers(
    contact_label: str,
    net: str | None,
    x_nm: int,
    y_nm: int,
    missing_layers: tuple[str, ...],
    assignments: tuple[PadAssignment, ...],
) -> tuple[str, ...]:
    """Limit missing-flash findings to layers where raster copper masks the loss."""
    matches: list[PadAssignment] = []
    for assignment in assignments:
        contact = assignment.contact
        if contact.label != contact_label:
            continue
        if net is not None and contact.net != net:
            continue
        if net is None and not contact.net.startswith("N/C:"):
            continue
        tolerance_nm = contact.coordinate_resolution_nm // 2 + 1
        observed = (round(contact.x_mm * _NM_PER_MM), round(contact.y_mm * _NM_PER_MM))
        expected = (x_nm, y_nm)
        if all(abs(left - right) <= tolerance_nm for left, right in zip(observed, expected)):
            matches.append(assignment)
    if not matches:
        return missing_layers
    if not any(assignment.components for assignment in matches):
        return ()
    raster_present: set[str] = {
        layer
        for assignment in matches
        if assignment.components
        for layer in missing_layers
        if layer not in assignment.missing_layers
    }
    return tuple(layer for layer in missing_layers if layer in raster_present)


def _land_aperture_shape(requirement: SourceLandRequirement) -> _ApertureShape:
    shapes: dict[_SourceLandShape, _ApertureShape] = {
        "circle": "C",
        "oval": "O",
        "rect": "R",
        "roundrect": "RR",
    }
    return shapes[requirement.shape]


def _source_land_shape(value: str | None) -> _SourceLandShape | None:
    if value == "circle":
        return "circle"
    if value == "oval":
        return "oval"
    if value == "rect":
        return "rect"
    if value == "roundrect":
        return "roundrect"
    return None


def _gerber_aperture_shape(value: str) -> _ApertureShape | None:
    if value == "C":
        return "C"
    if value == "O":
        return "O"
    if value == "R":
        return "R"
    if value == "RR":
        return "RR"
    return None


def _land_aperture_sizes(requirement: SourceLandRequirement) -> tuple[int, int, int]:
    if requirement.shape == "circle":
        return requirement.size_x_nm, 0, 0
    return requirement.size_x_nm, requirement.size_y_nm, requirement.roundrect_radius_nm


def _bucket(value_nm: int) -> int:
    return round(value_nm / _BUCKET_NM)


def _land_flash_index(
    features: tuple[GerberFeature, ...],
) -> dict[_LandFlashKey, list[_LandFlashPoint]]:
    index: dict[_LandFlashKey, list[_LandFlashPoint]] = {}
    for feature in features:
        if feature.kind != "flash" or feature.aperture is None or len(feature.points) != 1:
            continue
        aperture_shape_text, dimensions = feature.aperture
        aperture_shape = _gerber_aperture_shape(aperture_shape_text)
        if aperture_shape is None:
            continue
        rotation_mdeg = 0
        if aperture_shape == "C" and len(dimensions) == 1:
            size_x_mm, size_y_mm, radius_mm = dimensions[0], 0.0, 0.0
        elif aperture_shape in {"O", "R"} and len(dimensions) == 2:
            size_x_mm, size_y_mm, radius_mm = dimensions[0], dimensions[1], 0.0
        elif aperture_shape in {"R", "O"} and len(dimensions) == 3:
            size_x_mm, size_y_mm, radius_mm = dimensions[0], dimensions[1], 0.0
            rotation_mdeg = round(dimensions[2] * 1000) % 180_000
        elif aperture_shape == "RR" and len(dimensions) in {3, 4}:
            size_x_mm, size_y_mm, radius_mm = dimensions[:3]
            rotation_mdeg = round(dimensions[3] * 1000) % 180_000 if len(dimensions) == 4 else 0
        else:
            continue
        x_mm, y_mm = feature.points[0]
        point = (
            round(x_mm * _NM_PER_MM),
            round(y_mm * _NM_PER_MM),
            round(size_x_mm * _NM_PER_MM),
            round(size_y_mm * _NM_PER_MM),
            round(radius_mm * _NM_PER_MM),
            rotation_mdeg,
        )
        key = (
            aperture_shape,
            _bucket(point[0]),
            _bucket(point[1]),
            _bucket(point[2]),
            _bucket(point[3]),
            _bucket(point[4]),
        )
        index.setdefault(key, []).append(point)
    for points in index.values():
        points.sort()
    return index


def _take_matching_flash(
    available: dict[_LandFlashKey, list[_LandFlashPoint]],
    requirement: SourceLandRequirement,
) -> _LandFlashPoint | None:
    tolerance = GERBER_COORDINATE_QUANTIZATION_TOLERANCE_NM
    sizes = _land_aperture_sizes(requirement)
    expected = (requirement.x_nm, requirement.y_nm, *sizes)
    center = tuple(_bucket(value) for value in expected)
    shape = _land_aperture_shape(requirement)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dsx in (-1, 0, 1):
                for dsy in (-1, 0, 1):
                    for dr in (-1, 0, 1):
                        key = (
                            shape,
                            center[0] + dx,
                            center[1] + dy,
                            center[2] + dsx,
                            center[3] + dsy,
                            center[4] + dr,
                        )
                        candidates = available.get(key, [])
                        for index, candidate in enumerate(candidates):
                            if (
                                all(
                                    abs(left - right) <= tolerance
                                    for left, right in zip(candidate[:5], expected)
                                )
                                and abs(candidate[5] - requirement.aperture_rotation_mdeg) <= 1
                            ):
                                return candidates.pop(index)
    return None
