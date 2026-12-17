"""Authored three-footprint placement geometry and native evidence."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Literal

from pydantic import model_validator

from .model_primitives import Identifier, PositiveCount, StrictModel

if TYPE_CHECKING:
    from .pcb_connectivity_observations import PcbFootprintPlacementObservation


class PcbPlacementTriangle(StrictModel):
    """Minimum doubled area with two named anchors on the target's side."""

    references: tuple[Identifier, Identifier]
    minimum_twice_area_um2: PositiveCount

    @model_validator(mode="after")
    def distinct_anchors(self) -> PcbPlacementTriangle:
        if self.references[0].casefold() == self.references[1].casefold():
            raise ValueError("Placement triangle anchors must be distinct")
        return self


class PcbTriangleAnchorObservation(StrictModel):
    """Native center and side of an anchor, or an explicitly missing anchor."""

    reference: Identifier
    position_nm: tuple[int, int] | None = None
    side: Literal["F.Cu", "B.Cu"] | None = None

    @model_validator(mode="after")
    def complete_observation(self) -> PcbTriangleAnchorObservation:
        if (self.position_nm is None) != (self.side is None):
            raise ValueError("Triangle anchor position and side must be present together")
        return self


def triangle_twice_area_nm2(
    first: tuple[int, int], second: tuple[int, int], third: tuple[int, int]
) -> int:
    """Return the absolute cross product in integer square nanometers."""
    return abs(
        (second[0] - first[0]) * (third[1] - first[1])
        - (second[1] - first[1]) * (third[0] - first[0])
    )


def triangle_observations(
    triangle: PcbPlacementTriangle,
    board: Mapping[str, PcbFootprintPlacementObservation],
) -> tuple[PcbTriangleAnchorObservation, ...]:
    """Resolve the two authored references against the native board inventory."""
    result: list[PcbTriangleAnchorObservation] = []
    for reference in triangle.references:
        item = board.get(reference.casefold())
        result.append(
            PcbTriangleAnchorObservation(
                reference=reference,
                position_nm=None if item is None else item.position_nm,
                side=None if item is None else item.side,
            )
        )
    return tuple(result)


TriangleViolation = Literal[
    "board_triangle_anchor_missing", "board_triangle_side_mismatch", "board_triangle_area_mismatch"
]


def triangle_violations(
    triangle: PcbPlacementTriangle,
    position: tuple[int, int],
    side: Literal["F.Cu", "B.Cu"],
    anchors: tuple[PcbTriangleAnchorObservation, ...],
) -> tuple[TriangleViolation, ...]:
    """Compare a target center with the two ordered native anchor observations."""
    if tuple(item.reference for item in anchors) != triangle.references:
        raise ValueError("Triangle observations must match the authored anchors")
    first, second = anchors
    if first.position_nm is None or second.position_nm is None:
        return ("board_triangle_anchor_missing",)
    if first.side != side or second.side != side:
        return ("board_triangle_side_mismatch",)
    if triangle_twice_area_nm2(position, first.position_nm, second.position_nm) < (
        triangle.minimum_twice_area_um2 * 1_000_000
    ):
        return ("board_triangle_area_mismatch",)
    return ()
