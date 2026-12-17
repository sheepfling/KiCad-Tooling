"""Check shared-board constraints across fitted-reference assembly maps."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .pcb_placement_anchor_consistency import require_consistent_anchor_distances
from .pcb_placement_angle import (
    placement_angle_distance_microdegrees,
    placement_angle_ranges_overlap,
)
from .pcb_placement_position import (
    placement_distance_squared_nm2,
    placement_position_ranges_overlap,
)

if TYPE_CHECKING:
    from .pcb_required_fitted_reference_models import PcbRequiredFittedReference


def require_consistent_physical_placements(
    requirements: tuple[PcbRequiredFittedReference, ...],
) -> None:
    """Reject disjoint pairwise constraints for the same physical reference."""
    require_consistent_anchor_distances(requirements)
    known: dict[str, list[PcbRequiredFittedReference]] = {}
    for item in requirements:
        prior = known.setdefault(item.reference.casefold(), [])
        for other in prior:
            _compare_placements(item, other)
        prior.append(item)
        angles = tuple(
            (entry.expected_orientation_microdegrees, entry.orientation_tolerance_microdegrees or 0)
            for entry in prior
            if entry.expected_orientation_microdegrees is not None
        )
        positions = tuple(
            (entry.expected_position_nm, (entry.position_tolerance_um or 0) * 1000)
            for entry in prior
            if entry.expected_position_nm is not None
        )
        if not placement_position_ranges_overlap(positions):
            raise ValueError(f"Conflicting physical position requirements for {item.reference}")
        if not placement_angle_ranges_overlap(angles):
            raise ValueError(f"Conflicting physical orientation requirements for {item.reference}")


def _compare_placements(
    item: PcbRequiredFittedReference, other: PcbRequiredFittedReference
) -> None:
    if item.footprint != other.footprint:
        raise ValueError(f"Conflicting physical footprint requirements for {item.reference}")
    if item.expected_side and other.expected_side and item.expected_side != other.expected_side:
        raise ValueError(f"Conflicting physical side requirements for {item.reference}")
    if item.expected_position_nm is not None and other.expected_position_nm is not None:
        radius = ((item.position_tolerance_um or 0) + (other.position_tolerance_um or 0)) * 1000
        if (
            placement_distance_squared_nm2(item.expected_position_nm, other.expected_position_nm)
            > radius**2
        ):
            raise ValueError(f"Conflicting physical position requirements for {item.reference}")
    if (
        item.expected_orientation_microdegrees is not None
        and other.expected_orientation_microdegrees is not None
    ):
        tolerance = (item.orientation_tolerance_microdegrees or 0) + (
            other.orientation_tolerance_microdegrees or 0
        )
        if (
            placement_angle_distance_microdegrees(
                item.expected_orientation_microdegrees, other.expected_orientation_microdegrees
            )
            > tolerance
        ):
            raise ValueError(f"Conflicting physical orientation requirements for {item.reference}")
