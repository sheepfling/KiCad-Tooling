"""Compare authored board-only NPTH holes with native PCB drill evidence."""

from __future__ import annotations

from typing import Literal, TypedDict

from .pcb_connectivity_holes import PcbDrillHoleObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyHoleGeometry,
    PcbRequiredBoardOnlyHoleMismatch,
    PcbRequiredBoardOnlyReference,
)


class _ExpectedHoleEvidence(TypedDict, total=False):
    expected_shape: Literal["circle", "obround"]
    expected_center_nm: tuple[int, int]
    expected_drill_diameter_nm: int
    expected_centerline_endpoints_nm: tuple[tuple[int, int], tuple[int, int]]
    expected_drill_width_nm: int


class _ObservedHoleEvidence(TypedDict, total=False):
    observed_shape: Literal["circle", "oval", "other"]
    observed_center_nm: tuple[int, int]
    observed_drill_size_nm: tuple[int, int]
    observed_centerline_endpoints_nm: tuple[tuple[int, int], tuple[int, int]] | None


def _within_tolerance(first: int, second: int, tolerance: int) -> bool:
    return abs(first - second) <= tolerance


def _endpoint_match(
    expected: tuple[tuple[int, int], tuple[int, int]],
    observed: tuple[tuple[int, int], tuple[int, int]],
    tolerance: int,
) -> bool:
    def point_matches(left: tuple[int, int], right: tuple[int, int]) -> bool:
        return all(_within_tolerance(left[axis], right[axis], tolerance) for axis in (0, 1))

    return (
        point_matches(expected[0], observed[0]) and point_matches(expected[1], observed[1])
    ) or (point_matches(expected[0], observed[1]) and point_matches(expected[1], observed[0]))


def _matches(
    requirement: PcbRequiredBoardOnlyHoleGeometry,
    observed: PcbDrillHoleObservation,
) -> bool:
    if not observed.non_plated:
        return False
    if requirement.shape == "circle":
        assert requirement.center_nm is not None
        assert requirement.drill_diameter_nm is not None
        return (
            observed.shape == "circle"
            and all(
                _within_tolerance(
                    observed.position_nm[axis],
                    requirement.center_nm[axis],
                    requirement.position_tolerance_nm,
                )
                for axis in (0, 1)
            )
            and _within_tolerance(
                observed.drill_size_nm[0],
                requirement.drill_diameter_nm,
                requirement.drill_tolerance_nm,
            )
        )

    assert requirement.centerline_endpoints_nm is not None
    assert requirement.drill_width_nm is not None
    return (
        observed.shape == "oval"
        and observed.centerline_endpoints_nm is not None
        and _endpoint_match(
            requirement.centerline_endpoints_nm,
            observed.centerline_endpoints_nm,
            requirement.centerline_tolerance_nm,
        )
        and _within_tolerance(
            min(observed.drill_size_nm),
            requirement.drill_width_nm,
            requirement.drill_width_tolerance_nm,
        )
    )


def _expected_center(requirement: PcbRequiredBoardOnlyHoleGeometry) -> tuple[int, int]:
    if requirement.shape == "circle":
        assert requirement.center_nm is not None
        return requirement.center_nm
    assert requirement.centerline_endpoints_nm is not None
    first, second = requirement.centerline_endpoints_nm
    return ((first[0] + second[0]) // 2, (first[1] + second[1]) // 2)


def _nearest_key(
    requirement: PcbRequiredBoardOnlyHoleGeometry,
    observed: PcbDrillHoleObservation,
) -> tuple[int, int, str]:
    expected_center = _expected_center(requirement)
    center_distance = sum(
        abs(observed.position_nm[axis] - expected_center[axis]) for axis in (0, 1)
    )
    if requirement.shape == "circle":
        assert requirement.drill_diameter_nm is not None
        dimension_gap = abs(observed.drill_size_nm[0] - requirement.drill_diameter_nm)
    else:
        assert requirement.centerline_endpoints_nm is not None
        assert requirement.drill_width_nm is not None
        dimension_gap = abs(min(observed.drill_size_nm) - requirement.drill_width_nm)
        if observed.centerline_endpoints_nm is not None:
            direct_gap = sum(
                abs(
                    requirement.centerline_endpoints_nm[index][axis]
                    - observed.centerline_endpoints_nm[index][axis]
                )
                for index in (0, 1)
                for axis in (0, 1)
            )
            reverse_gap = sum(
                abs(
                    requirement.centerline_endpoints_nm[index][axis]
                    - observed.centerline_endpoints_nm[1 - index][axis]
                )
                for index in (0, 1)
                for axis in (0, 1)
            )
            center_distance += min(direct_gap, reverse_gap)
    return (center_distance, dimension_gap, observed.id.casefold())


def _expected_evidence(
    requirement: PcbRequiredBoardOnlyHoleGeometry,
) -> _ExpectedHoleEvidence:
    if requirement.shape == "circle":
        assert requirement.center_nm is not None
        assert requirement.drill_diameter_nm is not None
        return {
            "expected_shape": "circle",
            "expected_center_nm": requirement.center_nm,
            "expected_drill_diameter_nm": requirement.drill_diameter_nm,
        }
    assert requirement.centerline_endpoints_nm is not None
    assert requirement.drill_width_nm is not None
    return {
        "expected_shape": "obround",
        "expected_centerline_endpoints_nm": requirement.centerline_endpoints_nm,
        "expected_drill_width_nm": requirement.drill_width_nm,
    }


def _observed_evidence(observed: PcbDrillHoleObservation) -> _ObservedHoleEvidence:
    return {
        "observed_shape": observed.shape,
        "observed_center_nm": observed.position_nm,
        "observed_drill_size_nm": observed.drill_size_nm,
        "observed_centerline_endpoints_nm": observed.centerline_endpoints_nm,
    }


def compare_required_board_only_hole_geometry(
    requirement: PcbRequiredBoardOnlyReference,
    snapshot: PcbConnectivitySnapshot,
) -> tuple[PcbRequiredBoardOnlyHoleMismatch, ...]:
    """Match authored NPTH centers, circular drills, and obround slot axes one-to-one."""
    if not requirement.holes:
        return ()
    if int(snapshot.schema_version) < 25 or "drill_holes" not in snapshot.model_fields_set:
        raise ValueError(
            "Board-only hole geometry requires explicit native drill inventory schema 25+"
        )
    if (
        any(item.shape == "obround" for item in requirement.holes)
        and int(snapshot.schema_version) < 26
    ):
        raise ValueError("Board-only obround geometry requires native drill inventory schema 26+")

    observed = tuple(
        sorted(
            (
                item
                for item in snapshot.drill_holes
                if item.kind == "pad"
                and item.footprint_reference is not None
                and item.footprint_reference.casefold() == requirement.reference.casefold()
                and item.non_plated
            ),
            key=lambda item: item.id.casefold(),
        )
    )
    matched_ids: set[str] = set()
    accounted_ids: set[str] = set()
    mismatches: list[PcbRequiredBoardOnlyHoleMismatch] = []

    for expected in sorted(requirement.holes, key=lambda item: item.id.casefold()):
        candidates = tuple(item for item in observed if _matches(expected, item))
        unused = tuple(item for item in candidates if item.id.casefold() not in matched_ids)
        expected_fields = _expected_evidence(expected)
        if len(candidates) > 1:
            accounted_ids.update(item.id.casefold() for item in candidates)
            mismatches.append(
                PcbRequiredBoardOnlyHoleMismatch(
                    requirement_id=expected.id,
                    violation="ambiguous_match",
                    native_hole_ids=tuple(item.id for item in candidates),
                    **expected_fields,
                )
            )
            continue
        if len(unused) == 1:
            matched_ids.add(unused[0].id.casefold())
            accounted_ids.add(unused[0].id.casefold())
            continue
        if candidates and not unused:
            raise ValueError("Board-only hole requirements share a native geometry match")
        unmatched = tuple(item for item in observed if item.id.casefold() not in accounted_ids)
        if unmatched:
            nearest = min(unmatched, key=lambda item: _nearest_key(expected, item))
            accounted_ids.add(nearest.id.casefold())
            mismatches.append(
                PcbRequiredBoardOnlyHoleMismatch(
                    requirement_id=expected.id,
                    violation="geometry_mismatch",
                    native_hole_ids=(nearest.id,),
                    **expected_fields,
                    **_observed_evidence(nearest),
                )
            )
        else:
            mismatches.append(
                PcbRequiredBoardOnlyHoleMismatch(
                    requirement_id=expected.id,
                    violation="missing",
                    **expected_fields,
                )
            )

    for unexpected in observed:
        if unexpected.id.casefold() not in accounted_ids:
            mismatches.append(
                PcbRequiredBoardOnlyHoleMismatch(
                    requirement_id="unexpected_hole",
                    violation="unexpected",
                    native_hole_ids=(unexpected.id,),
                    **_observed_evidence(unexpected),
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
