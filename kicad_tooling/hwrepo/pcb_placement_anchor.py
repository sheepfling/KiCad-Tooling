"""Authored relative placement constraints between PCB footprints."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Identifier, NonEmptyText, NonNegativeCount, StrictModel
from .pcb_placement_position import placement_distance_squared_nm2


class PcbPlacementAnchor(StrictModel):
    """Inclusive distance bounds to a named physical footprint center."""

    reference: Identifier
    require_fitted: bool = False
    expected_footprint: NonEmptyText | None = None
    expected_side: Literal["F.Cu", "B.Cu"] | None = None
    minimum_distance_um: NonNegativeCount = 0
    maximum_distance_um: NonNegativeCount

    @model_validator(mode="after")
    def ordered_bounds(self) -> PcbPlacementAnchor:
        if self.minimum_distance_um > self.maximum_distance_um:
            raise ValueError("Placement anchor minimum cannot exceed maximum")
        return self


def anchor_distance_satisfied(
    position: tuple[int, int], anchor_position: tuple[int, int], anchor: PcbPlacementAnchor
) -> bool:
    squared = placement_distance_squared_nm2(position, anchor_position)
    return (
        (anchor.minimum_distance_um * 1000) ** 2
        <= squared
        <= (anchor.maximum_distance_um * 1000) ** 2
    )
