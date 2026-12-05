"""Compare supported mask openings with project-authored minimum areas."""

from __future__ import annotations

from dataclasses import dataclass

from .fabrication_aperture_areas import (
    feature_area_mm2,
    feature_intersects_pad,
    source_pad_area_mm2,
    supports_chamfered_rectangle,
)
from .fabrication_artwork_models import GerberLayer
from .fabrication_connectivity_models import FabricationMaskApertureMinimum
from .fabrication_contact_aperture_geometry import feature_contains_center
from .fabrication_contact_source import SourceComponentPad


@dataclass(frozen=True, slots=True)
class MaskApertureAreaObservation:
    """One exact pad requirement and either its measured ratio or review gap."""

    requirement: FabricationMaskApertureMinimum
    source_shape: str | None
    source_area_mm2: float | None
    aperture_area_mm2: float | None
    observed_area_ratio: float | None
    unreviewed_reason: str | None = None


def assess_mask_aperture_minimums(
    layers: tuple[GerberLayer, ...],
    pads: tuple[SourceComponentPad, ...],
    minimums: tuple[FabricationMaskApertureMinimum, ...],
) -> tuple[MaskApertureAreaObservation, ...]:
    """Measure one unambiguous centered opening for each authored minimum."""
    by_layer = {layer.layer.casefold(): layer for layer in layers}
    by_pad: dict[tuple[str, str], list[SourceComponentPad]] = {}
    for pad in pads:
        by_pad.setdefault((pad.reference.casefold(), pad.number.casefold()), []).append(pad)

    observations: list[MaskApertureAreaObservation] = []
    for requirement in minimums:
        matches = by_pad.get((requirement.reference.casefold(), requirement.pad.casefold()), [])
        if len(matches) != 1:
            observations.append(_unreviewed(requirement, "source_pad_missing_or_ambiguous"))
            continue
        pad = matches[0]
        if not pad.mask_layers_known or requirement.layer not in pad.mask_layers:
            observations.append(_unreviewed(requirement, "source_mask_layer_mismatch"))
            continue
        if pad.has_custom_padstack:
            observations.append(_unreviewed(requirement, "custom_padstack"))
            continue
        if pad.solder_mask_margin_nm is not None and pad.solder_mask_margin_nm < 0:
            observations.append(_unreviewed(requirement, "negative_mask_margin"))
            continue
        if pad.chamfer_corners and not supports_chamfered_rectangle(pad):
            observations.append(_unreviewed(requirement, "unsupported_source_chamfered_pad"))
            continue
        if pad.pad_shape == "roundrect" and pad.roundrect_rratio is None:
            observations.append(_unreviewed(requirement, "unsupported_source_roundrect_ratio"))
            continue
        source_area = source_pad_area_mm2(pad)
        if source_area is None:
            observations.append(_unreviewed(requirement, "unsupported_source_pad_shape"))
            continue
        source_shape = "chamfered_rect" if pad.chamfer_corners else pad.pad_shape
        layer = by_layer.get(requirement.layer.casefold())
        if layer is None:
            observations.append(_unreviewed(requirement, "mask_gerber_missing"))
            continue
        matching_features = tuple(
            feature
            for feature in layer.features
            if feature_contains_center(feature, pad.x_nm, -pad.y_nm)
        )
        if not matching_features:
            if any(feature_intersects_pad(feature, pad) for feature in layer.features):
                observations.append(_unreviewed(requirement, "offset_or_segmented_openings"))
                continue
            observations.append(
                MaskApertureAreaObservation(
                    requirement=requirement,
                    source_shape=source_shape,
                    source_area_mm2=source_area,
                    aperture_area_mm2=0.0,
                    observed_area_ratio=0.0,
                )
            )
            continue
        if len(matching_features) != 1:
            observations.append(_unreviewed(requirement, "multiple_centered_openings"))
            continue
        centered_feature = matching_features[0]
        if any(
            feature is not centered_feature and feature_intersects_pad(feature, pad)
            for feature in layer.features
        ):
            observations.append(_unreviewed(requirement, "offset_or_segmented_openings"))
            continue
        aperture_area = feature_area_mm2(centered_feature)
        if aperture_area is None:
            observations.append(_unreviewed(requirement, "unsupported_opening_geometry"))
            continue
        observations.append(
            MaskApertureAreaObservation(
                requirement=requirement,
                source_shape=source_shape,
                source_area_mm2=source_area,
                aperture_area_mm2=aperture_area,
                observed_area_ratio=aperture_area / source_area,
            )
        )
    return tuple(observations)


def _unreviewed(
    requirement: FabricationMaskApertureMinimum, reason: str
) -> MaskApertureAreaObservation:
    return MaskApertureAreaObservation(
        requirement=requirement,
        source_shape=None,
        source_area_mm2=None,
        aperture_area_mm2=None,
        observed_area_ratio=None,
        unreviewed_reason=reason,
    )
