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
    MaskApertureCoverage,
    PasteApertureCoverage,
)
from .fabrication_contact_mask import missing_source_mask_openings, source_mask_assessment
from .fabrication_contact_paste import missing_source_paste_openings, source_paste_assessment
from .fabrication_contact_source import SourceComponentPad


@dataclass(frozen=True, slots=True)
class FabricationApertureCoverage:
    """Typed source/artifact coverage results for both outer aperture families."""

    mask_coverage: MaskApertureCoverage
    mask_checked: int
    mask_unreviewed: int
    paste_coverage: PasteApertureCoverage
    paste_checked: int
    paste_unreviewed: int
    findings: tuple[FabricationConnectivityFinding, ...]
    unsupported_reasons: tuple[str, ...]


def evaluate_fabrication_apertures(
    gerber_paths: tuple[Path, ...],
    source_pads: tuple[SourceComponentPad, ...],
    *,
    check_mask: bool,
    check_paste: bool,
) -> FabricationApertureCoverage:
    """Compare explicitly assigned pad centers with their declared aperture artwork."""
    mask_coverage: MaskApertureCoverage = "unavailable" if check_mask else "disabled"
    mask_checked = 0
    mask_unreviewed = 0
    paste_coverage: PasteApertureCoverage = "unavailable" if check_paste else "disabled"
    paste_checked = 0
    paste_unreviewed = 0
    findings: list[FabricationConnectivityFinding] = []
    reasons: list[str] = []

    if check_mask:
        try:
            assessment = source_mask_assessment(source_pads)
            mask_unreviewed = len(assessment.unreviewed)
            layers = tuple(
                parse_gerber(path, layer)
                for path, layer in classify_solder_mask_files(
                    gerber_paths, assessment.required_layers
                )
            )
            mask_checked = len(assessment.requirements)
            mask_coverage = "partial" if assessment.unreviewed else "complete"
            reasons.extend(
                f"solder-mask aperture coverage is unavailable for {item.contact}: {item.reason}"
                for item in assessment.unreviewed
            )
            for missing in missing_source_mask_openings(layers, assessment.requirements):
                requirement = missing.requirement
                findings.append(
                    make_connectivity_finding(
                        "SOURCE_MASK_APERTURE_MISSING",
                        (requirement.contact,),
                        requirement.net,
                        (requirement.x_nm / 1_000_000, requirement.y_nm / 1_000_000),
                        missing_layers=(requirement.layer,),
                    )
                )
        except (OSError, UnicodeError, UnsupportedFabricationFormat, ValueError) as exc:
            mask_coverage = "unavailable"
            mask_checked = 0
            reasons.append(f"solder-mask aperture coverage is unavailable: {exc}")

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
            for missing in missing_source_paste_openings(paste_layers, assessment.requirements):
                requirement = missing.requirement
                findings.append(
                    make_connectivity_finding(
                        "SOURCE_PASTE_APERTURE_MISSING",
                        (requirement.contact,),
                        requirement.net,
                        (requirement.x_nm / 1_000_000, requirement.y_nm / 1_000_000),
                        missing_layers=(requirement.layer,),
                    )
                )
        except (OSError, UnicodeError, UnsupportedFabricationFormat, ValueError) as exc:
            paste_coverage = "unavailable"
            paste_checked = 0
            reasons.append(f"solder-paste aperture coverage is unavailable: {exc}")

    return FabricationApertureCoverage(
        mask_coverage=mask_coverage,
        mask_checked=mask_checked,
        mask_unreviewed=mask_unreviewed,
        paste_coverage=paste_coverage,
        paste_checked=paste_checked,
        paste_unreviewed=paste_unreviewed,
        findings=tuple(findings),
        unsupported_reasons=tuple(reasons),
    )
