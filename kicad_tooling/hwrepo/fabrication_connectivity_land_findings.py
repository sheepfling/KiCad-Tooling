"""Assemble source-bound copper land-flash findings from artwork and raster evidence."""

from __future__ import annotations

from .fabrication_artwork import GerberLayer
from .fabrication_connectivity_findings import make_connectivity_finding
from .fabrication_connectivity_models import FabricationConnectivityFinding
from .fabrication_connectivity_raster import PadAssignment
from .fabrication_contact_chamfer import (
    ChamferedLandOutlineReview,
    ChamferedLandRequirement,
    missing_chamfered_land_flashes,
)
from .fabrication_contact_land import (
    SourceLandRequirement,
    missing_source_land_flashes,
    raster_visible_missing_contact_layers,
    raster_visible_missing_layers,
)


def source_land_flash_findings(
    layers: tuple[GerberLayer, ...],
    land_requirements: tuple[SourceLandRequirement, ...],
    chamfered_requirements: tuple[ChamferedLandRequirement, ...],
    assignments: tuple[PadAssignment, ...],
) -> tuple[FabricationConnectivityFinding, ...]:
    """Report missing supported land flashes only when raster copper masks absence."""
    findings: list[FabricationConnectivityFinding] = []
    for missing in missing_source_land_flashes(layers, land_requirements):
        requirement = missing.requirement
        visible_layers = raster_visible_missing_layers(missing, assignments)
        if visible_layers:
            findings.append(
                make_connectivity_finding(
                    "SOURCE_LAND_FLASH_MISSING",
                    (requirement.contact,),
                    requirement.net,
                    (requirement.x_nm / 1_000_000, requirement.y_nm / 1_000_000),
                    missing_layers=visible_layers,
                )
            )
    for missing in missing_chamfered_land_flashes(layers, chamfered_requirements):
        requirement = missing.requirement
        visible_layers = raster_visible_missing_contact_layers(
            requirement.contact,
            requirement.net,
            requirement.x_nm,
            requirement.y_nm,
            missing.layers,
            assignments,
        )
        if visible_layers:
            findings.append(
                make_connectivity_finding(
                    "SOURCE_LAND_FLASH_MISSING",
                    (requirement.contact,),
                    requirement.net,
                    (requirement.x_nm / 1_000_000, requirement.y_nm / 1_000_000),
                    missing_layers=visible_layers,
                )
            )
    return tuple(findings)


def resolve_chamfered_land_geometry_coverage(
    findings: list[FabricationConnectivityFinding],
    reviews: tuple[ChamferedLandOutlineReview, ...],
) -> list[FabricationConnectivityFinding]:
    """Clear matched chamfer coverage and label centered but changed outlines."""
    status_by_source_pad = {
        (
            review.requirement.contact,
            review.requirement.x_nm,
            review.requirement.y_nm,
            review.requirement.contact_layer,
        ): review.status
        for review in reviews
    }
    resolved: list[FabricationConnectivityFinding] = []
    for finding in findings:
        evidence = finding.land_coverage_evidence
        if (
            finding.code != "SOURCE_LAND_GEOMETRY_UNREVIEWED"
            or evidence is None
            or evidence.reason != "unsupported_chamfered_pad"
            or len(finding.contacts) != 1
            or finding.location_mm is None
        ):
            resolved.append(finding)
            continue

        key = (
            finding.contacts[0],
            round(finding.location_mm[0] * 1_000_000),
            round(finding.location_mm[1] * 1_000_000),
            evidence.contact_layer,
        )
        status = status_by_source_pad.get(key)
        if status == "matched":
            continue
        if status == "mismatched":
            finding = finding.model_copy(
                update={
                    "land_coverage_evidence": evidence.model_copy(
                        update={"reason": "chamfered_outline_mismatch"}
                    )
                }
            )
        resolved.append(finding)
    return resolved
