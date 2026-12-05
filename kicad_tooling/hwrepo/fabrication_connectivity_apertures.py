"""Coordinate opt-in source-pad checks against mask and paste Gerber artwork."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .fabrication_artwork import (
    UnsupportedFabricationFormat,
    classify_solder_mask_files,
    classify_solder_paste_files,
    parse_gerber,
)
from .fabrication_connectivity_findings import make_connectivity_finding
from .fabrication_connectivity_models import (
    FabricationConnectivityFinding,
    FabricationConnectivityMaskAreaEvidence,
    FabricationConnectivityPasteAreaEvidence,
    FabricationMaskApertureMinimum,
    FabricationPasteApertureMinimum,
    MaskApertureCoverage,
    MaskAreaMinimumCoverage,
    PasteApertureCoverage,
    PasteAreaMinimumCoverage,
)
from .fabrication_contact_mask import missing_source_mask_openings, source_mask_assessment
from .fabrication_contact_paste import missing_source_paste_openings, source_paste_assessment
from .fabrication_contact_source import SourceComponentPad
from .fabrication_mask_area_minimums import assess_mask_aperture_minimums
from .fabrication_paste_area_minimums import assess_paste_aperture_minimums


@dataclass(frozen=True, slots=True)
class FabricationApertureCoverage:
    """Typed source/artifact coverage results for both outer aperture families."""

    mask_coverage: MaskApertureCoverage
    mask_checked: int
    mask_unreviewed: int
    mask_minimum_coverage: MaskAreaMinimumCoverage
    mask_minimums_declared: int
    mask_minimums_checked: int
    mask_minimums_unreviewed: int
    paste_coverage: PasteApertureCoverage
    paste_checked: int
    paste_unreviewed: int
    paste_minimum_coverage: PasteAreaMinimumCoverage
    paste_minimums_declared: int
    paste_minimums_checked: int
    paste_minimums_unreviewed: int
    findings: tuple[FabricationConnectivityFinding, ...]
    unsupported_reasons: tuple[str, ...]


def evaluate_fabrication_apertures(
    gerber_paths: tuple[Path, ...],
    source_pads: tuple[SourceComponentPad, ...],
    *,
    check_mask: bool,
    check_paste: bool,
    mask_minimums: tuple[FabricationMaskApertureMinimum, ...] = (),
    paste_minimums: tuple[FabricationPasteApertureMinimum, ...] = (),
) -> FabricationApertureCoverage:
    """Compare explicitly assigned pad centers with their declared aperture artwork."""
    mask_coverage: MaskApertureCoverage = "unavailable" if check_mask else "disabled"
    mask_checked = 0
    mask_unreviewed = 0
    mask_minimum_coverage: MaskAreaMinimumCoverage = "unavailable" if mask_minimums else "disabled"
    mask_minimums_checked = 0
    mask_minimums_unreviewed = 0
    paste_coverage: PasteApertureCoverage = "unavailable" if check_paste else "disabled"
    paste_checked = 0
    paste_unreviewed = 0
    paste_minimum_coverage: PasteAreaMinimumCoverage = (
        "unavailable" if paste_minimums else "disabled"
    )
    paste_minimums_checked = 0
    paste_minimums_unreviewed = 0
    findings: list[FabricationConnectivityFinding] = []
    reasons: list[str] = []

    if check_mask:
        try:
            assessment = source_mask_assessment(source_pads)
            mask_unreviewed = len(assessment.unreviewed)
            needed_layers = set(assessment.required_layers)
            needed_layers.update(item.layer for item in mask_minimums)
            required_layers = tuple(
                layer for layer in ("F.Mask", "B.Mask") if layer in needed_layers
            )
            layers = tuple(
                parse_gerber(path, layer)
                for path, layer in classify_solder_mask_files(gerber_paths, required_layers)
            )
            mask_checked = len(assessment.requirements)
            mask_coverage = "partial" if assessment.unreviewed else "complete"
            reasons.extend(
                f"solder-mask aperture coverage is unavailable for {item.contact}: {item.reason}"
                for item in assessment.unreviewed
            )
            observations = (
                assess_mask_aperture_minimums(layers, source_pads, mask_minimums)
                if mask_minimums
                else ()
            )
            confirmed_zero_area_keys = {
                (
                    f"{item.requirement.reference}-{item.requirement.pad}".casefold(),
                    item.requirement.layer.casefold(),
                )
                for item in observations
                if item.unreviewed_reason is None and item.aperture_area_mm2 == 0
            }
            for missing in missing_source_mask_openings(layers, assessment.requirements):
                requirement = missing.requirement
                if (requirement.contact.casefold(), requirement.layer.casefold()) in (
                    confirmed_zero_area_keys
                ):
                    continue
                findings.append(
                    make_connectivity_finding(
                        "SOURCE_MASK_APERTURE_MISSING",
                        (requirement.contact,),
                        requirement.net,
                        (requirement.x_nm / 1_000_000, requirement.y_nm / 1_000_000),
                        missing_layers=(requirement.layer,),
                    )
                )
            if mask_minimums:
                for observation in observations:
                    if observation.unreviewed_reason is not None:
                        mask_minimums_unreviewed += 1
                        reasons.append(
                            "mask aperture minimum is unreviewed for "
                            f"{observation.requirement.reference}-{observation.requirement.pad} "
                            f"on {observation.requirement.layer}: {observation.unreviewed_reason}"
                        )
                        continue
                    mask_minimums_checked += 1
                    assert observation.source_area_mm2 is not None
                    assert observation.aperture_area_mm2 is not None
                    assert observation.observed_area_ratio is not None
                    if observation.observed_area_ratio < observation.requirement.minimum_area_ratio:
                        location = next(
                            pad
                            for pad in source_pads
                            if pad.reference.casefold()
                            == observation.requirement.reference.casefold()
                            and pad.number.casefold() == observation.requirement.pad.casefold()
                        )
                        evidence = FabricationConnectivityMaskAreaEvidence(
                            layer=observation.requirement.layer,
                            source_shape=observation.source_shape or "unknown",
                            source_area_mm2=round(observation.source_area_mm2, 12),
                            aperture_area_mm2=round(observation.aperture_area_mm2, 12),
                            observed_area_ratio=round(observation.observed_area_ratio, 12),
                            minimum_area_ratio=observation.requirement.minimum_area_ratio,
                        )
                        findings.append(
                            make_connectivity_finding(
                                "SOURCE_MASK_APERTURE_BELOW_MINIMUM_AREA",
                                (f"{location.reference}-{location.number}",),
                                location.net_name,
                                (location.x_nm / 1_000_000, location.y_nm / 1_000_000),
                                mask_area_evidence=evidence,
                            )
                        )
                mask_minimum_coverage = "partial" if mask_minimums_unreviewed else "complete"
        except (OSError, UnicodeError, UnsupportedFabricationFormat, ValueError) as exc:
            mask_coverage = "unavailable"
            mask_checked = 0
            reasons.append(f"solder-mask aperture coverage is unavailable: {exc}")
            if mask_minimums:
                mask_minimum_coverage = "unavailable"
                mask_minimums_checked = 0
                mask_minimums_unreviewed = len(mask_minimums)

    if check_paste:
        try:
            assessment = source_paste_assessment(source_pads)
            paste_unreviewed = len(assessment.unreviewed)
            paste_layers = (
                tuple(
                    parse_gerber(path, layer)
                    for path, layer in classify_solder_paste_files(
                        gerber_paths, assessment.required_layers
                    )
                )
                if assessment.required_layers
                else ()
            )
            paste_checked = len(assessment.requirements)
            paste_coverage = "partial" if assessment.unreviewed else "complete"
            reasons.extend(
                f"solder-paste aperture coverage is unavailable for {item.contact}: {item.reason}"
                for item in assessment.unreviewed
            )
            observations = (
                assess_paste_aperture_minimums(paste_layers, source_pads, paste_minimums)
                if paste_minimums
                else ()
            )
            confirmed_zero_area_keys = {
                (
                    item.requirement.reference.casefold(),
                    item.requirement.pad.casefold(),
                    item.requirement.layer.casefold(),
                )
                for item in observations
                if item.unreviewed_reason is None and item.aperture_area_mm2 == 0
            }
            for missing in missing_source_paste_openings(paste_layers, assessment.requirements):
                requirement = missing.requirement
                if (
                    requirement.reference is not None
                    and requirement.pad_number is not None
                    and (
                        requirement.reference.casefold(),
                        requirement.pad_number.casefold(),
                        requirement.layer.casefold(),
                    )
                    in confirmed_zero_area_keys
                ):
                    continue
                findings.append(
                    make_connectivity_finding(
                        "SOURCE_PASTE_APERTURE_MISSING",
                        (requirement.contact,),
                        requirement.net,
                        (requirement.x_nm / 1_000_000, requirement.y_nm / 1_000_000),
                        missing_layers=(requirement.layer,),
                    )
                )
            if paste_minimums:
                for observation in observations:
                    if observation.unreviewed_reason is not None:
                        paste_minimums_unreviewed += 1
                        reasons.append(
                            "paste aperture minimum is unreviewed for "
                            f"{observation.requirement.reference}-{observation.requirement.pad} "
                            f"on {observation.requirement.layer}: {observation.unreviewed_reason}"
                        )
                        continue
                    paste_minimums_checked += 1
                    assert observation.source_area_mm2 is not None
                    assert observation.aperture_area_mm2 is not None
                    assert observation.observed_area_ratio is not None
                    if observation.observed_area_ratio < observation.requirement.minimum_area_ratio:
                        location = next(
                            pad
                            for pad in source_pads
                            if pad.reference.casefold()
                            == observation.requirement.reference.casefold()
                            and pad.number.casefold() == observation.requirement.pad.casefold()
                        )
                        evidence = FabricationConnectivityPasteAreaEvidence(
                            layer=observation.requirement.layer,
                            source_shape=observation.source_shape or "unknown",
                            source_area_mm2=round(observation.source_area_mm2, 12),
                            aperture_area_mm2=round(observation.aperture_area_mm2, 12),
                            observed_area_ratio=round(observation.observed_area_ratio, 12),
                            minimum_area_ratio=observation.requirement.minimum_area_ratio,
                        )
                        findings.append(
                            make_connectivity_finding(
                                "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA",
                                (f"{location.reference}-{location.number}",),
                                location.net_name,
                                (location.x_nm / 1_000_000, location.y_nm / 1_000_000),
                                paste_area_evidence=evidence,
                            )
                        )
                paste_minimum_coverage = "partial" if paste_minimums_unreviewed else "complete"
        except (OSError, UnicodeError, UnsupportedFabricationFormat, ValueError) as exc:
            paste_coverage = "unavailable"
            paste_checked = 0
            reasons.append(f"solder-paste aperture coverage is unavailable: {exc}")
            if paste_minimums:
                paste_minimum_coverage = "unavailable"
                paste_minimums_checked = 0
                paste_minimums_unreviewed = len(paste_minimums)

    return FabricationApertureCoverage(
        mask_coverage=mask_coverage,
        mask_checked=mask_checked,
        mask_unreviewed=mask_unreviewed,
        mask_minimum_coverage=mask_minimum_coverage,
        mask_minimums_declared=len(mask_minimums),
        mask_minimums_checked=mask_minimums_checked,
        mask_minimums_unreviewed=mask_minimums_unreviewed,
        paste_coverage=paste_coverage,
        paste_checked=paste_checked,
        paste_unreviewed=paste_unreviewed,
        paste_minimum_coverage=paste_minimum_coverage,
        paste_minimums_declared=len(paste_minimums),
        paste_minimums_checked=paste_minimums_checked,
        paste_minimums_unreviewed=paste_minimums_unreviewed,
        findings=tuple(findings),
        unsupported_reasons=tuple(reasons),
    )
