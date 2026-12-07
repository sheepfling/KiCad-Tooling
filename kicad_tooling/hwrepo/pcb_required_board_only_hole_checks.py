"""Compare authored board-only mechanical holes with native PCB drill evidence."""

from __future__ import annotations

from .pcb_connectivity_holes import PcbDrillHoleObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyHoleGeometry,
    PcbRequiredBoardOnlyHoleMismatch,
    PcbRequiredBoardOnlyReference,
)


def _matches(
    requirement: PcbRequiredBoardOnlyHoleGeometry,
    observed: PcbDrillHoleObservation,
) -> bool:
    return (
        observed.shape == "circle"
        and observed.non_plated
        and abs(observed.position_nm[0] - requirement.center_nm[0])
        <= requirement.position_tolerance_nm
        and abs(observed.position_nm[1] - requirement.center_nm[1])
        <= requirement.position_tolerance_nm
        and abs(observed.drill_size_nm[0] - requirement.drill_diameter_nm)
        <= requirement.drill_tolerance_nm
    )


def compare_required_board_only_hole_geometry(
    requirement: PcbRequiredBoardOnlyReference,
    snapshot: PcbConnectivitySnapshot,
) -> tuple[PcbRequiredBoardOnlyHoleMismatch, ...]:
    """Match authored circular NPTH positions and drill diameters one-to-one."""
    if not requirement.holes:
        return ()
    if snapshot.schema_version != "25" or "drill_holes" not in snapshot.model_fields_set:
        raise ValueError(
            "Board-only hole geometry requires explicit native drill inventory schema 25"
        )

    observed = tuple(
        sorted(
            (
                item
                for item in snapshot.drill_holes
                if item.kind == "pad"
                and item.footprint_reference is not None
                and item.footprint_reference.casefold() == requirement.reference.casefold()
            ),
            key=lambda item: item.id.casefold(),
        )
    )
    non_plated_circles = tuple(
        item for item in observed if item.non_plated and item.shape == "circle"
    )
    matched_ids: set[str] = set()
    accounted_ids: set[str] = set()
    mismatches: list[PcbRequiredBoardOnlyHoleMismatch] = []

    for expected in sorted(requirement.holes, key=lambda item: item.id.casefold()):
        candidates = tuple(item for item in non_plated_circles if _matches(expected, item))
        unused = tuple(item for item in candidates if item.id.casefold() not in matched_ids)
        if len(candidates) > 1:
            accounted_ids.update(item.id.casefold() for item in candidates)
            mismatches.append(
                PcbRequiredBoardOnlyHoleMismatch(
                    requirement_id=expected.id,
                    violation="ambiguous_match",
                    native_hole_ids=tuple(item.id for item in candidates),
                    expected_center_nm=expected.center_nm,
                    expected_drill_diameter_nm=expected.drill_diameter_nm,
                )
            )
            continue
        if len(unused) == 1:
            matched_ids.add(unused[0].id.casefold())
            accounted_ids.add(unused[0].id.casefold())
            continue
        if candidates and not unused:
            raise ValueError("Board-only hole requirements share a native geometry match")
        unmatched = tuple(
            item for item in non_plated_circles if item.id.casefold() not in accounted_ids
        )
        if unmatched:
            nearest = min(
                unmatched,
                key=lambda item: (
                    abs(item.position_nm[0] - expected.center_nm[0])
                    + abs(item.position_nm[1] - expected.center_nm[1]),
                    abs(item.drill_size_nm[0] - expected.drill_diameter_nm),
                    item.id.casefold(),
                ),
            )
            accounted_ids.add(nearest.id.casefold())
            mismatches.append(
                PcbRequiredBoardOnlyHoleMismatch(
                    requirement_id=expected.id,
                    violation="geometry_mismatch",
                    native_hole_ids=(nearest.id,),
                    expected_center_nm=expected.center_nm,
                    observed_center_nm=nearest.position_nm,
                    expected_drill_diameter_nm=expected.drill_diameter_nm,
                    observed_drill_size_nm=nearest.drill_size_nm,
                )
            )
        else:
            mismatches.append(
                PcbRequiredBoardOnlyHoleMismatch(
                    requirement_id=expected.id,
                    violation="missing",
                    expected_center_nm=expected.center_nm,
                    expected_drill_diameter_nm=expected.drill_diameter_nm,
                )
            )

    for unexpected in non_plated_circles:
        if unexpected.id.casefold() not in accounted_ids:
            mismatches.append(
                PcbRequiredBoardOnlyHoleMismatch(
                    requirement_id="unexpected_hole",
                    violation="unexpected",
                    native_hole_ids=(unexpected.id,),
                    observed_center_nm=unexpected.position_nm,
                    observed_drill_size_nm=unexpected.drill_size_nm,
                )
            )
    return tuple(
        sorted(
            mismatches,
            key=lambda item: (
                item.requirement_id.casefold(),
                item.violation,
                item.native_hole_ids,
            ),
        )
    )
