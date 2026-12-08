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
    """One explicitly required circular NPTH or obround slot geometry."""

    id: Identifier
    shape: Literal["circle", "obround"] = "circle"
    center_nm: tuple[int, int] | None = None
    position_tolerance_nm: NonNegativeCount = 0
    drill_diameter_nm: PositiveCount | None = None
    drill_tolerance_nm: NonNegativeCount = 0
    centerline_endpoints_nm: tuple[tuple[int, int], tuple[int, int]] | None = None
    centerline_tolerance_nm: NonNegativeCount = 0
    drill_width_nm: PositiveCount | None = None
    drill_width_tolerance_nm: NonNegativeCount = 0

    @model_validator(mode="after")
    def complete_geometry(self) -> PcbRequiredBoardOnlyHoleGeometry:
        if self.shape == "circle":
            if self.center_nm is None or self.drill_diameter_nm is None:
                raise ValueError("Circular board-only holes need a center and drill diameter")
            if (
                self.centerline_endpoints_nm is not None
                or self.centerline_tolerance_nm
                or self.drill_width_nm is not None
                or self.drill_width_tolerance_nm
            ):
                raise ValueError("Circular board-only holes cannot declare slot geometry")
            return self
        if (
            self.centerline_endpoints_nm is None
            or self.centerline_endpoints_nm[0] == self.centerline_endpoints_nm[1]
            or self.drill_width_nm is None
        ):
            raise ValueError(
                "Obround board-only holes need distinct centerline endpoints and width"
            )
        if (
            self.center_nm is not None
            or self.position_tolerance_nm
            or self.drill_diameter_nm is not None
            or self.drill_tolerance_nm
        ):
            raise ValueError("Obround board-only holes cannot declare circular geometry")
        return self


class PcbRequiredBoardOnlyHoleMismatch(StrictModel):
    """One authored NPTH expectation that fails native PCB evidence."""

    requirement_id: Identifier
    violation: Literal["missing", "geometry_mismatch", "ambiguous_match", "unexpected"]
    expected_shape: Literal["circle", "obround"] | None = None
    observed_shape: Literal["circle", "oval", "other"] | None = None
    native_hole_ids: tuple[NonEmptyText, ...] = ()
    expected_center_nm: tuple[int, int] | None = None
    observed_center_nm: tuple[int, int] | None = None
    expected_drill_diameter_nm: PositiveCount | None = None
    observed_drill_size_nm: tuple[PositiveCount, PositiveCount] | None = None
    expected_centerline_endpoints_nm: tuple[tuple[int, int], tuple[int, int]] | None = None
    observed_centerline_endpoints_nm: tuple[tuple[int, int], tuple[int, int]] | None = None
    expected_drill_width_nm: PositiveCount | None = None

    @model_validator(mode="after")
    def complete_geometry_evidence(self) -> PcbRequiredBoardOnlyHoleMismatch:
        if self.violation == "unexpected":
            if (
                self.expected_shape is not None
                or self.expected_center_nm is not None
                or self.expected_drill_diameter_nm is not None
                or self.expected_centerline_endpoints_nm is not None
                or self.expected_drill_width_nm is not None
                or not self.native_hole_ids
                or self.observed_center_nm is None
                or self.observed_drill_size_nm is None
                or self.observed_shape is None
            ):
                raise ValueError(
                    "Unexpected-hole evidence needs native geometry and no expectation"
                )
        elif self.expected_shape == "circle":
            if self.expected_center_nm is None or self.expected_drill_diameter_nm is None:
                raise ValueError("Circular-hole mismatch needs authored geometry")
        elif self.expected_shape == "obround":
            if (
                self.expected_centerline_endpoints_nm is None
                or self.expected_drill_width_nm is None
            ):
                raise ValueError("Obround mismatch needs authored slot geometry")
        else:
            raise ValueError("Expected-hole mismatch needs an authored shape")
        if self.violation == "ambiguous_match" and len(self.native_hole_ids) < 2:
            raise ValueError("Ambiguous-hole evidence needs multiple native candidates")
        if self.violation == "missing" and (
            self.native_hole_ids
            or self.observed_center_nm is not None
            or self.observed_drill_size_nm is not None
            or self.observed_shape is not None
            or self.observed_centerline_endpoints_nm is not None
        ):
            raise ValueError("Missing-hole evidence cannot contain an observed candidate")
        if self.violation == "geometry_mismatch" and (
            len(self.native_hole_ids) != 1
            or self.observed_center_nm is None
            or self.observed_drill_size_nm is None
            or self.observed_shape is None
        ):
            raise ValueError("Geometry-mismatch evidence needs one complete native observation")
        return self


class PcbRequiredBoardOnlyReference(StrictModel):
    """One exact reference and footprint identity required on the PCB only."""

    reference: Identifier
    footprint: NonEmptyText
    basis: NonEmptyText
    holes: tuple[PcbRequiredBoardOnlyHoleGeometry, ...] = ()
    npth_board_edge_clearance_rule_name: Identifier | None = None
    npth_board_edge_clearance_minimum_nm: PositiveCount | None = None
    npth_board_copper_clearance_rule_name: Identifier | None = None
    npth_board_copper_clearance_minimum_nm: PositiveCount | None = None

    @model_validator(mode="after")
    def validate_hole_requirements(self) -> PcbRequiredBoardOnlyReference:
        edge_clearance_is_declared = (
            self.npth_board_edge_clearance_rule_name is not None
            or self.npth_board_edge_clearance_minimum_nm is not None
        )
        if edge_clearance_is_declared and (
            self.npth_board_edge_clearance_rule_name is None
            or self.npth_board_edge_clearance_minimum_nm is None
        ):
            raise ValueError("NPTH board-edge clearance needs both a native rule name and minimum")
        copper_clearance_is_declared = (
            self.npth_board_copper_clearance_rule_name is not None
            or self.npth_board_copper_clearance_minimum_nm is not None
        )
        if copper_clearance_is_declared and (
            self.npth_board_copper_clearance_rule_name is None
            or self.npth_board_copper_clearance_minimum_nm is None
        ):
            raise ValueError("NPTH copper clearance needs both a native rule name and minimum")
        if (edge_clearance_is_declared or copper_clearance_is_declared) and not self.holes:
            raise ValueError("NPTH clearance needs authored NPTH hole geometry")
        ids = tuple(item.id.casefold() for item in self.holes)
        if len(ids) != len(set(ids)):
            raise ValueError("Board-only hole IDs must be unique case-insensitively")
        for index, first in enumerate(self.holes):
            for second in self.holes[index + 1 :]:
                if _hole_tolerance_envelopes_overlap(first, second):
                    raise ValueError(
                        "Board-only hole tolerance envelopes must not overlap ambiguously"
                    )
        return self


def _hole_tolerance_envelopes_overlap(
    first: PcbRequiredBoardOnlyHoleGeometry,
    second: PcbRequiredBoardOnlyHoleGeometry,
) -> bool:
    if first.shape != second.shape:
        return False
    if first.shape == "circle":
        assert first.center_nm is not None and second.center_nm is not None
        assert first.drill_diameter_nm is not None and second.drill_diameter_nm is not None
        position_overlap = all(
            abs(first.center_nm[axis] - second.center_nm[axis])
            <= first.position_tolerance_nm + second.position_tolerance_nm
            for axis in (0, 1)
        )
        drill_overlap = (
            abs(first.drill_diameter_nm - second.drill_diameter_nm)
            <= first.drill_tolerance_nm + second.drill_tolerance_nm
        )
        return position_overlap and drill_overlap

    assert first.centerline_endpoints_nm is not None
    assert second.centerline_endpoints_nm is not None
    assert first.drill_width_nm is not None and second.drill_width_nm is not None
    first_endpoints = first.centerline_endpoints_nm
    second_endpoints = second.centerline_endpoints_nm
    assert first_endpoints is not None and second_endpoints is not None
    endpoint_tolerance = first.centerline_tolerance_nm + second.centerline_tolerance_nm

    def endpoints_overlap(first_index: int, second_index: int) -> bool:
        return all(
            abs(first_endpoints[first_index][axis] - second_endpoints[second_index][axis])
            <= endpoint_tolerance
            for axis in (0, 1)
        )

    same_order = endpoints_overlap(0, 0) and endpoints_overlap(1, 1)
    reversed_order = endpoints_overlap(0, 1) and endpoints_overlap(1, 0)
    width_overlap = (
        abs(first.drill_width_nm - second.drill_width_nm)
        <= first.drill_width_tolerance_nm + second.drill_width_tolerance_nm
    )
    return (same_order or reversed_order) and width_overlap


class PcbRequiredBoardOnlyReferenceMap(StrictModel):
    """Reviewed base-assembly requirements for explicit board-only references."""

    schema_version: Literal["1", "2", "3", "4", "5"] = "1"
    basis: NonEmptyText
    requirements: Annotated[tuple[PcbRequiredBoardOnlyReference, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_references(self) -> PcbRequiredBoardOnlyReferenceMap:
        references = tuple(item.reference.casefold() for item in self.requirements)
        if len(set(references)) != len(references):
            raise ValueError("Required board-only references must be unique case-insensitively")
        holes = tuple(hole for item in self.requirements for hole in item.holes)
        has_hole_geometry = bool(holes)
        has_obround_geometry = any(item.shape == "obround" for item in holes)
        clearance_rules = tuple(
            item.npth_board_edge_clearance_rule_name
            for item in self.requirements
            if item.npth_board_edge_clearance_rule_name is not None
        )
        copper_clearance_rules = tuple(
            item.npth_board_copper_clearance_rule_name
            for item in self.requirements
            if item.npth_board_copper_clearance_rule_name is not None
        )
        has_edge_clearance = bool(clearance_rules)
        has_copper_clearance = bool(copper_clearance_rules)
        if self.schema_version == "1" and has_hole_geometry:
            raise ValueError("Board-only hole geometry requires map schema version 2")
        if self.schema_version not in {"4", "5"} and has_edge_clearance:
            raise ValueError("NPTH board-edge clearance requirements need map schema version 4")
        if self.schema_version != "5" and has_copper_clearance:
            raise ValueError("NPTH copper clearance requirements need map schema version 5")
        if self.schema_version == "2" and (not has_hole_geometry or has_obround_geometry):
            raise ValueError("Board-only map schema version 2 supports circular hole geometry")
        if self.schema_version == "3" and not has_obround_geometry:
            raise ValueError("Board-only map schema version 3 needs obround geometry requirements")
        if self.schema_version == "4" and (not has_hole_geometry or not has_edge_clearance):
            raise ValueError(
                "Board-only map schema version 4 needs hole geometry and an NPTH edge rule"
            )
        if self.schema_version == "5" and (
            not has_hole_geometry or not (has_edge_clearance or has_copper_clearance)
        ):
            raise ValueError(
                "Board-only map schema version 5 needs hole geometry and an NPTH clearance rule"
            )
        all_clearance_rules = (*clearance_rules, *copper_clearance_rules)
        if len(all_clearance_rules) != len({rule.casefold() for rule in all_clearance_rules}):
            raise ValueError("NPTH clearance rule names must be unique across targets")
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
