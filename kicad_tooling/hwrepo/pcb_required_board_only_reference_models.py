"""Project-authored requirements for exact board-only PCB references."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NonEmptyText,
    NonNegativeCount,
    PositiveCount,
    StrictModel,
)


class PcbRequiredBoardOnlyHoleGeometry(StrictModel):
    """One explicitly required circular NPTH center and finished drill diameter."""

    id: Identifier
    center_nm: tuple[int, int]
    position_tolerance_nm: NonNegativeCount = 0
    drill_diameter_nm: PositiveCount
    drill_tolerance_nm: NonNegativeCount = 0


class PcbRequiredBoardOnlyHoleMismatch(StrictModel):
    """One authored circular NPTH expectation that fails native PCB evidence."""

    requirement_id: Identifier
    violation: Literal["missing", "geometry_mismatch", "ambiguous_match", "unexpected"]
    native_hole_ids: tuple[NonEmptyText, ...] = ()
    expected_center_nm: tuple[int, int] | None = None
    observed_center_nm: tuple[int, int] | None = None
    expected_drill_diameter_nm: PositiveCount | None = None
    observed_drill_size_nm: tuple[PositiveCount, PositiveCount] | None = None

    @model_validator(mode="after")
    def complete_geometry_evidence(self) -> PcbRequiredBoardOnlyHoleMismatch:
        if self.violation == "unexpected":
            if (
                self.expected_center_nm is not None
                or self.expected_drill_diameter_nm is not None
                or not self.native_hole_ids
                or self.observed_center_nm is None
                or self.observed_drill_size_nm is None
            ):
                raise ValueError(
                    "Unexpected-hole evidence needs native geometry and no expectation"
                )
        elif self.expected_center_nm is None or self.expected_drill_diameter_nm is None:
            raise ValueError("Expected-hole mismatch needs authored geometry")
        if self.violation == "ambiguous_match" and len(self.native_hole_ids) < 2:
            raise ValueError("Ambiguous-hole evidence needs multiple native candidates")
        if self.violation == "missing" and (
            self.native_hole_ids or self.observed_center_nm is not None
        ):
            raise ValueError("Missing-hole evidence cannot contain an observed candidate")
        if self.violation == "geometry_mismatch" and (
            len(self.native_hole_ids) != 1
            or self.observed_center_nm is None
            or self.observed_drill_size_nm is None
        ):
            raise ValueError("Geometry-mismatch evidence needs one complete native observation")
        return self


class PcbRequiredBoardOnlyReference(StrictModel):
    """One exact reference and footprint identity required on the PCB only."""

    reference: Identifier
    footprint: NonEmptyText
    basis: NonEmptyText
    holes: tuple[PcbRequiredBoardOnlyHoleGeometry, ...] = ()

    @model_validator(mode="after")
    def unique_hole_ids(self) -> PcbRequiredBoardOnlyReference:
        ids = tuple(item.id.casefold() for item in self.holes)
        if len(ids) != len(set(ids)):
            raise ValueError("Board-only hole IDs must be unique case-insensitively")
        for index, first in enumerate(self.holes):
            for second in self.holes[index + 1 :]:
                position_overlap = all(
                    abs(first.center_nm[axis] - second.center_nm[axis])
                    <= first.position_tolerance_nm + second.position_tolerance_nm
                    for axis in (0, 1)
                )
                drill_overlap = (
                    abs(first.drill_diameter_nm - second.drill_diameter_nm)
                    <= first.drill_tolerance_nm + second.drill_tolerance_nm
                )
                if position_overlap and drill_overlap:
                    raise ValueError(
                        "Board-only hole tolerance envelopes must not overlap ambiguously"
                    )
        return self


class PcbRequiredBoardOnlyReferenceMap(StrictModel):
    """Reviewed base-assembly requirements for explicit board-only references."""

    schema_version: Literal["1", "2"] = "1"
    basis: NonEmptyText
    requirements: Annotated[tuple[PcbRequiredBoardOnlyReference, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_references(self) -> PcbRequiredBoardOnlyReferenceMap:
        references = tuple(item.reference.casefold() for item in self.requirements)
        if len(set(references)) != len(references):
            raise ValueError("Required board-only references must be unique case-insensitively")
        has_hole_geometry = any(item.holes for item in self.requirements)
        if self.schema_version == "1" and has_hole_geometry:
            raise ValueError("Board-only hole geometry requires map schema version 2")
        if self.schema_version == "2" and not has_hole_geometry:
            raise ValueError("Board-only map schema version 2 needs hole geometry requirements")
        return self


PcbRequiredBoardOnlyReferenceViolation = Literal[
    "schematic_reference_present",
    "board_reference_missing",
    "board_footprint_mismatch",
    "required_hole_geometry_mismatch",
]


class PcbRequiredBoardOnlyReferenceMismatch(StrictModel):
    """One authored board-only requirement that does not match source evidence."""

    reference: Identifier
    basis: NonEmptyText
    expected_footprint: NonEmptyText
    schematic_footprint: str | None = None
    board_footprint: NonEmptyText | None = None
    violations: Annotated[tuple[PcbRequiredBoardOnlyReferenceViolation, ...], Field(min_length=1)]
    hole_mismatches: tuple[PcbRequiredBoardOnlyHoleMismatch, ...] = ()

    @model_validator(mode="after")
    def unique_violations(self) -> PcbRequiredBoardOnlyReferenceMismatch:
        if len(set(self.violations)) != len(self.violations):
            raise ValueError("Required board-only reference violations must be unique")
        mismatch_ids = tuple(
            (item.requirement_id.casefold(), item.violation, item.native_hole_ids)
            for item in self.hole_mismatches
        )
        if len(set(mismatch_ids)) != len(mismatch_ids):
            raise ValueError("Required board-only hole mismatch evidence must be unique")
        if bool(self.hole_mismatches) != ("required_hole_geometry_mismatch" in self.violations):
            raise ValueError("Board-only hole mismatch evidence and violations must agree")
        return self


class PcbRequiredBoardOnlyReferenceCoverage(StrictModel):
    """Evidence state and mismatches for an authored board-only reference map."""

    status: Literal["COMPLETE", "BLOCKED", "DISABLED"] = "DISABLED"
    mode: Literal["review", "block", "off"] = "off"
    map_sha256: Digest | None = None
    requirement_count: NonNegativeCount = 0
    mismatches: tuple[PcbRequiredBoardOnlyReferenceMismatch, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def consistent_coverage(self) -> PcbRequiredBoardOnlyReferenceCoverage:
        references = tuple(item.reference.casefold() for item in self.mismatches)
        if len(set(references)) != len(references):
            raise ValueError("Required board-only mismatch references must be unique")
        if self.status == "COMPLETE":
            if (
                self.mode == "off"
                or self.map_sha256 is None
                or self.requirement_count == 0
                or self.issue is not None
                or len(self.mismatches) > self.requirement_count
            ):
                raise ValueError("Complete board-only reference coverage needs map evidence")
        elif self.status == "BLOCKED":
            if self.mode == "off" or self.issue is None or self.mismatches:
                raise ValueError("Blocked board-only reference coverage needs an issue")
        elif (
            self.mode != "off"
            or self.map_sha256 is not None
            or self.requirement_count != 0
            or self.mismatches
            or self.issue is not None
        ):
            raise ValueError("Disabled board-only reference coverage cannot contain evidence")
        return self
