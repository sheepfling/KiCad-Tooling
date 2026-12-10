"""Typed review candidates for fabrication drill and netlist comparison."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, NonNegativeCount, StrictModel


class FabricationDrillFinding(StrictModel):
    code: Literal[
        "MISSING_PLATED_DRILL",
        "UNEXPECTED_PLATED_DRILL",
        "MISSING_UNPLATED_DRILL",
        "UNEXPECTED_UNPLATED_DRILL",
        "UNSUPPORTED_EVIDENCE",
    ]
    location: NonEmptyText
    message: NonEmptyText


class FabricationDrillReview(StrictModel):
    """Review supported plated and unplated drill centers against IPC-D-356."""

    status: Literal["MATCHED", "REVIEW"]
    kicad_version: NonEmptyText
    coordinate_origin: Literal["absolute", "plot"]
    # Accept the prior serialized value so retained reports remain readable.
    scope: Literal[
        "plated_drill_locations_only",
        "plated_and_unplated_drill_locations",
    ] = "plated_and_unplated_drill_locations"
    tolerance_nm: NonNegativeCount = 5_000
    netlist_plated_location_count: NonNegativeCount = 0
    plated_drill_hit_count: NonNegativeCount = 0
    netlist_unplated_location_count: NonNegativeCount = 0
    unplated_drill_hit_count: NonNegativeCount = 0
    matched_location_count: NonNegativeCount = 0
    findings: tuple[FabricationDrillFinding, ...] = ()

    @model_validator(mode="after")
    def findings_match_status(self) -> FabricationDrillReview:
        if self.scope == "plated_drill_locations_only" and (
            self.netlist_unplated_location_count or self.unplated_drill_hit_count
        ):
            raise ValueError("Legacy plated-only scope cannot include unplated drill counts")
        if self.status == "MATCHED":
            if self.findings:
                raise ValueError("MATCHED drill review cannot contain findings")
            if self.netlist_plated_location_count != self.plated_drill_hit_count:
                raise ValueError("MATCHED drill review must have equal plated locations")
            if self.netlist_unplated_location_count != self.unplated_drill_hit_count:
                raise ValueError("MATCHED drill review must have equal unplated locations")
            if self.matched_location_count != (
                self.netlist_plated_location_count + self.netlist_unplated_location_count
            ):
                raise ValueError("MATCHED drill review must match every supported location")
        elif not self.findings:
            raise ValueError("REVIEW drill result needs a localized finding")
        return self
