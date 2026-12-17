"""Compare authored placement anchors with native PCB footprint observations."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from .pcb_connectivity_observations import PcbFootprintPlacementObservation
from .pcb_placement_anchor import anchor_distance_satisfied
from .pcb_required_fitted_reference_models import (
    PcbRequiredFittedReference,
    PcbRequiredFittedReferenceViolation,
)


def anchor_position(
    requirement: PcbRequiredFittedReference, board: Mapping[str, PcbFootprintPlacementObservation]
) -> tuple[int, int] | None:
    anchor = requirement.placement_anchor
    observed = None if anchor is None else board.get(anchor.reference.casefold())
    return None if observed is None else observed.position_nm


def anchor_dnp(
    requirement: PcbRequiredFittedReference, board: Mapping[str, PcbFootprintPlacementObservation]
) -> bool | None:
    anchor = requirement.placement_anchor
    observed = None if anchor is None else board.get(anchor.reference.casefold())
    return None if observed is None else observed.dnp


def anchor_footprint(
    requirement: PcbRequiredFittedReference, board: Mapping[str, PcbFootprintPlacementObservation]
) -> str | None:
    anchor = requirement.placement_anchor
    observed = None if anchor is None else board.get(anchor.reference.casefold())
    return None if observed is None else observed.footprint


def anchor_side(
    requirement: PcbRequiredFittedReference, board: Mapping[str, PcbFootprintPlacementObservation]
) -> Literal["F.Cu", "B.Cu"] | None:
    anchor = requirement.placement_anchor
    observed = None if anchor is None else board.get(anchor.reference.casefold())
    return None if observed is None else observed.side


def anchor_violations(
    requirement: PcbRequiredFittedReference,
    footprint: PcbFootprintPlacementObservation,
    board: Mapping[str, PcbFootprintPlacementObservation],
) -> tuple[PcbRequiredFittedReferenceViolation, ...]:
    anchor = requirement.placement_anchor
    if anchor is None:
        return ()
    position = anchor_position(requirement, board)
    if position is None:
        return ("board_anchor_missing",)
    violations: list[PcbRequiredFittedReferenceViolation] = []
    if anchor.require_fitted and anchor_dnp(requirement, board):
        violations.append("board_anchor_dnp")
    if (
        anchor.expected_footprint is not None
        and anchor_footprint(requirement, board) != anchor.expected_footprint
    ):
        violations.append("board_anchor_identity_mismatch")
    if anchor.expected_side is not None and anchor_side(requirement, board) != anchor.expected_side:
        violations.append("board_anchor_side_mismatch")
    if not anchor_distance_satisfied(footprint.position_nm, position, anchor):
        violations.append("board_anchor_distance_mismatch")
    return tuple(violations)
