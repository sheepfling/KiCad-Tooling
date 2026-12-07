"""Project-authored requirements for exact board-only PCB references."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import Digest, Identifier, NonEmptyText, NonNegativeCount, StrictModel


class PcbRequiredBoardOnlyReference(StrictModel):
    """One exact reference and footprint identity required on the PCB only."""

    reference: Identifier
    footprint: NonEmptyText
    basis: NonEmptyText


class PcbRequiredBoardOnlyReferenceMap(StrictModel):
    """Reviewed base-assembly requirements for explicit board-only references."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: Annotated[tuple[PcbRequiredBoardOnlyReference, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_references(self) -> PcbRequiredBoardOnlyReferenceMap:
        references = tuple(item.reference.casefold() for item in self.requirements)
        if len(set(references)) != len(references):
            raise ValueError("Required board-only references must be unique case-insensitively")
        return self


PcbRequiredBoardOnlyReferenceViolation = Literal[
    "schematic_reference_present",
    "board_reference_missing",
    "board_footprint_mismatch",
]


class PcbRequiredBoardOnlyReferenceMismatch(StrictModel):
    """One authored board-only requirement that does not match source evidence."""

    reference: Identifier
    basis: NonEmptyText
    expected_footprint: NonEmptyText
    schematic_footprint: str | None = None
    board_footprint: NonEmptyText | None = None
    violations: Annotated[tuple[PcbRequiredBoardOnlyReferenceViolation, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_violations(self) -> PcbRequiredBoardOnlyReferenceMismatch:
        if len(set(self.violations)) != len(self.violations):
            raise ValueError("Required board-only reference violations must be unique")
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
