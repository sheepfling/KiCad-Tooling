"""Assemble source-bound copper land-flash findings from artwork and raster evidence."""

from __future__ import annotations

from .fabrication_artwork import GerberLayer
from .fabrication_connectivity_findings import make_connectivity_finding
from .fabrication_connectivity_models import FabricationConnectivityFinding
from .fabrication_connectivity_raster import PadAssignment
from .fabrication_contact_chamfer import (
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
