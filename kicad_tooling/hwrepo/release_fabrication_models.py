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
        "DRILL_SIZE_MISMATCH",
        "UNSUPPORTED_EVIDENCE",
    ]
    location: NonEmptyText
    message: NonEmptyText
    d356_drill_diameter_nm: NonNegativeCount | None = None
    excellon_tool_diameter_nm: NonNegativeCount | None = None
    diameter_tolerance_nm: NonNegativeCount | None = None

    @model_validator(mode="after")
    def size_evidence_matches_code(self) -> FabricationDrillFinding:
        values = (
            self.d356_drill_diameter_nm,
            self.excellon_tool_diameter_nm,
            self.diameter_tolerance_nm,
        )
        if self.code == "DRILL_SIZE_MISMATCH":
            if (
                self.d356_drill_diameter_nm is None
                or self.excellon_tool_diameter_nm is None
                or self.diameter_tolerance_nm is None
            ):
                raise ValueError("Drill-size mismatch needs both diameters and its tolerance")
            if (
                self.d356_drill_diameter_nm <= 0
                or self.excellon_tool_diameter_nm <= 0
                or self.diameter_tolerance_nm <= 0
            ):
                raise ValueError("Drill-size evidence needs positive diameters and tolerance")
            if abs(self.d356_drill_diameter_nm - self.excellon_tool_diameter_nm) <= (
                self.diameter_tolerance_nm
            ):
                raise ValueError("Drill-size mismatch must exceed its recorded tolerance")
        elif any(value is not None for value in values):
            raise ValueError("Only drill-size findings can carry diameter comparison evidence")
        return self


class FabricationDrillReview(StrictModel):
    """Review supported plated and unplated drill locations and sizes."""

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
