"""Typed review candidates for fabrication drill and netlist comparison."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, NonNegativeCount, StrictModel


class FabricationDrillFinding(StrictModel):
    code: Literal[
        "MISSING_PLATED_DRILL",
        "UNEXPECTED_PLATED_DRILL",
        "UNSUPPORTED_EVIDENCE",
    ]
    location: NonEmptyText
    message: NonEmptyText


class FabricationDrillReview(StrictModel):
    """Review only whether plated through-drill centers agree with IPC-D-356."""

    status: Literal["MATCHED", "REVIEW"]
    kicad_version: NonEmptyText
    coordinate_origin: Literal["absolute", "plot"]
    scope: Literal["plated_drill_locations_only"] = "plated_drill_locations_only"
    tolerance_nm: NonNegativeCount = 5_000
    netlist_plated_location_count: NonNegativeCount = 0
    plated_drill_hit_count: NonNegativeCount = 0
    matched_location_count: NonNegativeCount = 0
    findings: tuple[FabricationDrillFinding, ...] = ()

    @model_validator(mode="after")
    def findings_match_status(self) -> FabricationDrillReview:
        if self.status == "MATCHED":
            if self.findings or self.netlist_plated_location_count != self.plated_drill_hit_count:
                raise ValueError("MATCHED drill review must have equal locations and no findings")
            if self.matched_location_count != self.netlist_plated_location_count:
                raise ValueError("MATCHED drill review must match every plated netlist location")
        elif not self.findings:
            raise ValueError("REVIEW drill result needs a localized finding")
        return self
