"""Project-authored requirements for references that must be fitted on a PCB."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import Digest, Identifier, NonEmptyText, NonNegativeCount, StrictModel
from .pcb_placement_anchor import PcbPlacementAnchor, anchor_distance_satisfied
from .pcb_placement_angle import placement_angle_distance_microdegrees
from .pcb_placement_position import placement_distance_squared_nm2
from .pcb_placement_triangle import (
    PcbPlacementTriangle,
    PcbTriangleAnchorObservation,
    triangle_violations,
)
from .pcb_required_fitted_placement_consistency import require_consistent_physical_placements

PcbSide = Literal["F.Cu", "B.Cu"]
PlacementAngle = Annotated[int, Field(ge=0, lt=360_000_000)]
PlacementTolerance = Annotated[int, Field(ge=0, le=180_000_000)]


class PcbRequiredFittedReference(StrictModel):
    """One independently reviewed component reference required in an assembly."""

    reference: Identifier
    footprint: NonEmptyText
    basis: NonEmptyText
    symbol: NonEmptyText | None = None
    part_id: Identifier | None = None
    expected_side: PcbSide | None = None
    placement_anchor: PcbPlacementAnchor | None = None
    placement_triangle: PcbPlacementTriangle | None = None
    expected_position_nm: tuple[int, int] | None = None
    position_tolerance_um: NonNegativeCount | None = None
    expected_orientation_microdegrees: PlacementAngle | None = None
    orientation_tolerance_microdegrees: PlacementTolerance | None = None

    @model_validator(mode="after")
    def orientation_requires_target(self) -> PcbRequiredFittedReference:
        if (
            self.placement_anchor is not None
            and self.placement_anchor.reference.casefold() == self.reference.casefold()
        ):
            raise ValueError("Placement anchor must be a different footprint")
        if self.placement_triangle is not None and self.reference.casefold() in {
            ref.casefold() for ref in self.placement_triangle.references
        }:
            raise ValueError("Placement triangle must use three distinct footprints")
        if self.position_tolerance_um is not None and self.expected_position_nm is None:
            raise ValueError("Placement position tolerance requires an expected position")
        if (
            self.orientation_tolerance_microdegrees is not None
            and self.expected_orientation_microdegrees is None
        ):
            raise ValueError("Placement orientation tolerance requires an expected orientation")
        return self


class PcbRequiredFittedReferenceVariant(StrictModel):
    """Required fitted-reference list for one exact KiCad assembly variant."""

    variant: NonEmptyText
    requirements: Annotated[tuple[PcbRequiredFittedReference, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_references(self) -> PcbRequiredFittedReferenceVariant:
        references = tuple(item.reference.casefold() for item in self.requirements)
        if len(set(references)) != len(references):
            raise ValueError("Variant fitted-reference requirements must be unique")
        return self


class PcbRequiredFittedReferenceMap(StrictModel):
    """Project-owned list of exact PCB component identities that must be fitted."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: tuple[PcbRequiredFittedReference, ...] = ()
    variants: tuple[PcbRequiredFittedReferenceVariant, ...] = ()

    @model_validator(mode="after")
    def unique_references(self) -> PcbRequiredFittedReferenceMap:
        if not self.requirements and not self.variants:
            raise ValueError("Required fitted-reference map needs base or variant requirements")
        references = tuple(item.reference.casefold() for item in self.requirements)
        if len(set(references)) != len(references):
            raise ValueError("Required fitted PCB references must be unique case-insensitively")
        variants = tuple(item.variant.casefold() for item in self.variants)
        if len(set(variants)) != len(variants):
            raise ValueError("Required fitted-reference variants must be unique case-insensitively")
        require_consistent_physical_placements(
            self.requirements
            + tuple(item for variant in self.variants for item in variant.requirements)
        )
        return self


PcbRequiredFittedReferenceViolation = Literal[
    "schematic_reference_missing",
    "schematic_component_dnp",
    "schematic_footprint_unassigned",
    "schematic_footprint_mismatch",
    "schematic_symbol_missing",
    "schematic_symbol_mismatch",
    "schematic_part_id_mismatch",
    "board_footprint_missing",
    "board_footprint_dnp",
    "board_footprint_mismatch",
    "board_side_mismatch",
    "board_orientation_mismatch",
    "board_position_mismatch",
    "board_anchor_missing",
    "board_anchor_dnp",
    "board_anchor_identity_mismatch",
    "board_anchor_side_mismatch",
    "board_anchor_distance_mismatch",
    "board_triangle_anchor_missing",
    "board_triangle_side_mismatch",
    "board_triangle_area_mismatch",
]


class PcbRequiredFittedReferenceMismatch(StrictModel):
    """One required-reference record that does not satisfy its fitted identity."""

    reference: Identifier
    variant: NonEmptyText | None = None
    basis: NonEmptyText
    expected_footprint: NonEmptyText
    expected_symbol: NonEmptyText | None = None
    observed_symbol: str | None = None
    expected_part_id: Identifier | None = None
    observed_part_id: Identifier | None = None
    schematic_footprint: str | None = None
    board_footprint: NonEmptyText | None = None
    expected_side: PcbSide | None = None
    observed_side: PcbSide | None = None
    placement_anchor: PcbPlacementAnchor | None = None
    placement_triangle: PcbPlacementTriangle | None = None
    triangle_anchors: tuple[PcbTriangleAnchorObservation, ...] = ()
    board_triangle_side: PcbSide | None = None
    anchor_dnp: bool | None = None
    anchor_footprint: NonEmptyText | None = None
    anchor_side: PcbSide | None = None
    anchor_position_nm: tuple[int, int] | None = None
    board_position_nm: tuple[int, int] | None = None
    expected_position_nm: tuple[int, int] | None = None
    observed_position_nm: tuple[int, int] | None = None
    position_tolerance_um: NonNegativeCount | None = None
    expected_orientation_microdegrees: PlacementAngle | None = None
    observed_orientation_microdegrees: PlacementAngle | None = None
    orientation_tolerance_microdegrees: PlacementTolerance | None = None
    schematic_dnp: bool | None = None
    board_dnp: bool | None = None
    violations: Annotated[tuple[PcbRequiredFittedReferenceViolation, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_violations(self) -> PcbRequiredFittedReferenceMismatch:
        if len(set(self.violations)) != len(self.violations):
            raise ValueError("Required fitted PCB violations must be unique")
        if "board_side_mismatch" in self.violations and (
            self.expected_side is None
            or self.observed_side is None
            or self.expected_side == self.observed_side
        ):
            raise ValueError(
                "PCB side mismatch evidence needs distinct expected and observed sides"
            )
        triangle_codes = {
            "board_triangle_anchor_missing",
            "board_triangle_side_mismatch",
            "board_triangle_area_mismatch",
        }
        if self.placement_triangle is None:
            if (
                self.triangle_anchors
                or self.board_triangle_side
                or triangle_codes.intersection(self.violations)
            ):
                raise ValueError("Triangle evidence requires an authored placement triangle")
        elif self.triangle_anchors:
            if self.board_position_nm is None or self.board_triangle_side is None:
                raise ValueError("Triangle evidence requires target position and side")
            expected = triangle_violations(
                self.placement_triangle,
                self.board_position_nm,
                self.board_triangle_side,
                self.triangle_anchors,
            )
            if set(expected) != triangle_codes.intersection(self.violations):
                raise ValueError("Triangle violations must match native observations")
        elif triangle_codes.intersection(self.violations):
            raise ValueError("Triangle violations require native observations")
        if "board_anchor_dnp" in self.violations and (
            self.placement_anchor is None
            or not self.placement_anchor.require_fitted
            or self.anchor_dnp is not True
        ):
            raise ValueError("Placement anchor DNP mismatch requires fitted evidence")
        if "board_anchor_identity_mismatch" in self.violations and (
            self.placement_anchor is None
            or self.placement_anchor.expected_footprint is None
            or self.anchor_footprint is None
            or self.anchor_footprint == self.placement_anchor.expected_footprint
        ):
            raise ValueError("Placement anchor identity mismatch requires distinct footprints")
        if "board_anchor_side_mismatch" in self.violations and (
            self.placement_anchor is None
            or self.placement_anchor.expected_side is None
            or self.anchor_side is None
            or self.anchor_side == self.placement_anchor.expected_side
        ):
            raise ValueError("Placement anchor side mismatch requires distinct sides")
        if "board_anchor_missing" in self.violations and (
            self.placement_anchor is None or self.anchor_position_nm is not None
        ):
            raise ValueError("Missing placement anchor evidence must identify the absent anchor")
        if "board_anchor_distance_mismatch" in self.violations and (
            self.placement_anchor is None
            or self.anchor_position_nm is None
            or self.board_position_nm is None
            or anchor_distance_satisfied(
                self.board_position_nm, self.anchor_position_nm, self.placement_anchor
            )
        ):
            raise ValueError("Placement anchor mismatch requires an out-of-range distance")
        if "board_position_mismatch" in self.violations and (
            self.expected_position_nm is None
            or self.observed_position_nm is None
            or placement_distance_squared_nm2(self.expected_position_nm, self.observed_position_nm)
            <= ((self.position_tolerance_um or 0) * 1000) ** 2
        ):
            raise ValueError("PCB position mismatch needs evidence outside the authored tolerance")
        if "board_orientation_mismatch" in self.violations and (
            self.expected_orientation_microdegrees is None
            or self.observed_orientation_microdegrees is None
            or placement_angle_distance_microdegrees(
                self.expected_orientation_microdegrees, self.observed_orientation_microdegrees
            )
            <= (self.orientation_tolerance_microdegrees or 0)
        ):
            raise ValueError(
                "PCB orientation mismatch needs evidence outside the authored tolerance"
            )
        return self


class PcbRequiredFittedReferenceCoverage(StrictModel):
    """Evidence state and mismatches for a project-authored fitted-reference map."""

    status: Literal["COMPLETE", "BLOCKED", "DISABLED"] = "DISABLED"
    mode: Literal["review", "block", "off"] = "off"
    map_sha256: Digest | None = None
    requirement_count: NonNegativeCount = 0
    mismatches: tuple[PcbRequiredFittedReferenceMismatch, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def consistent_coverage(self) -> PcbRequiredFittedReferenceCoverage:
        references = tuple(
            ("" if item.variant is None else item.variant.casefold(), item.reference.casefold())
            for item in self.mismatches
        )
        if len(set(references)) != len(references):
            raise ValueError("Required fitted PCB mismatch references must be unique")
        if self.status == "COMPLETE":
            if (
                self.mode == "off"
                or self.map_sha256 is None
                or self.requirement_count == 0
                or self.issue is not None
                or len(self.mismatches) > self.requirement_count
            ):
                raise ValueError("Complete required fitted PCB coverage needs valid map evidence")
        elif self.status == "BLOCKED":
            if self.mode == "off" or self.issue is None or self.mismatches:
                raise ValueError(
                    "Blocked required fitted PCB coverage needs an active mode and issue"
                )
        elif (
            self.mode != "off"
            or self.map_sha256 is not None
            or self.requirement_count != 0
            or self.mismatches
            or self.issue is not None
        ):
            raise ValueError("Disabled required fitted PCB coverage cannot contain evidence")
        return self
