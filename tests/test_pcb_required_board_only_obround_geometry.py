"""Authored NPTH obround slot geometry and exact native evidence checks."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_holes import PcbDrillHoleObservation
from kicad_tooling.hwrepo.pcb_required_board_only_hole_checks import (
    compare_required_board_only_hole_geometry,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_checks import (
    required_board_only_reference_map_sha256,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyHoleGeometry,
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from tests.pcb_required_board_only_hole_support import (
    FOOTPRINT,
    hole,
    hole_snapshot,
    requirement,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.required_board_only_reference"),
]

_ENDPOINTS = ((39_000_000, 30_000_000), (41_000_000, 30_000_000))


def obround_requirement_map(
    *,
    endpoints: tuple[tuple[int, int], tuple[int, int]] = _ENDPOINTS,
    endpoint_tolerance_nm: int = 50_000,
    width_nm: int = 2_000_000,
    width_tolerance_nm: int = 25_000,
) -> PcbRequiredBoardOnlyReferenceMap:
    return PcbRequiredBoardOnlyReferenceMap(
        schema_version="3",
        basis="synthetic approved obround drawing geometry",
        requirements=(
            PcbRequiredBoardOnlyReference(
                reference="H1",
                footprint=FOOTPRINT,
                basis="required base-board NPTH slot",
                holes=(
                    PcbRequiredBoardOnlyHoleGeometry(
                        id="mount-slot-1",
                        shape="obround",
                        centerline_endpoints_nm=endpoints,
                        centerline_tolerance_nm=endpoint_tolerance_nm,
                        drill_width_nm=width_nm,
                        drill_width_tolerance_nm=width_tolerance_nm,
                    ),
                ),
            ),
        ),
    )


def obround_hole(
    *,
    identity: str = "pad:33333333-3333-4333-8333-333333333333",
    endpoints: tuple[tuple[int, int], tuple[int, int]] | None = _ENDPOINTS,
    drill_size_nm: tuple[int, int] = (4_000_000, 2_000_000),
    non_plated: bool = True,
) -> PcbDrillHoleObservation:
    return PcbDrillHoleObservation(
        id=identity,
        kind="pad",
        pad_uuid=identity.removeprefix("pad:"),
        footprint_reference="H1",
        footprint=FOOTPRINT,
        position_nm=(40_000_000, 30_000_000),
        drill_size_nm=drill_size_nm,
        shape="oval",
        centerline_endpoints_nm=endpoints,
        non_plated=non_plated,
        surfaces=("front", "back"),
    )


def test_obround_orientation_and_width_fault_have_a_reversed_endpoint_control() -> None:
    specification = obround_requirement_map()
    reversed_control = obround_hole(endpoints=tuple(reversed(_ENDPOINTS)))
    assert (
        compare_required_board_only_hole_geometry(
            specification.requirements[0],
            hole_snapshot(reversed_control, schema_version="26"),
        )
        == ()
    )

    rotated_fault = obround_hole(endpoints=((40_000_000, 31_000_000), (40_000_000, 29_000_000)))
    (mismatch,) = compare_required_board_only_hole_geometry(
        specification.requirements[0], hole_snapshot(rotated_fault, schema_version="26")
    )
    assert mismatch.violation == "geometry_mismatch"
    assert mismatch.expected_shape == "obround"
    assert mismatch.observed_shape == "oval"
    assert mismatch.expected_centerline_endpoints_nm == _ENDPOINTS
    assert mismatch.observed_centerline_endpoints_nm == (
        (40_000_000, 31_000_000),
        (40_000_000, 29_000_000),
    )


def test_obround_endpoint_and_width_tolerances_are_inclusive() -> None:
    boundary = obround_hole(
        endpoints=((39_050_000, 29_950_000), (41_050_000, 29_950_000)),
        drill_size_nm=(4_025_000, 2_025_000),
    )

    assert (
        compare_required_board_only_hole_geometry(
            obround_requirement_map().requirements[0],
            hole_snapshot(boundary, schema_version="26"),
        )
        == ()
    )


def test_obround_requirements_need_schema_26_centerline_evidence() -> None:
    legacy_slot = hole_snapshot(obround_hole(endpoints=None), schema_version="25")
    with pytest.raises(ValueError, match="schema 26"):
        compare_required_board_only_hole_geometry(
            obround_requirement_map().requirements[0], legacy_slot
        )
    with pytest.raises(ValueError, match="centerline evidence"):
        hole_snapshot(obround_hole(endpoints=None), schema_version="26")


def test_circular_map_reports_an_unexpected_obround_npth() -> None:
    (mismatch,) = compare_required_board_only_hole_geometry(
        requirement().requirements[0],
        hole_snapshot(hole(), obround_hole(endpoints=None)),
    )
    assert mismatch.violation == "unexpected"
    assert mismatch.observed_shape == "oval"
    assert mismatch.native_hole_ids == ("pad:33333333-3333-4333-8333-333333333333",)


def test_obround_map_schema_and_duplicate_tolerance_envelopes_are_checked() -> None:
    specification = obround_requirement_map()
    with pytest.raises(ValueError, match="schema version 2"):
        PcbRequiredBoardOnlyReferenceMap(
            schema_version="2",
            basis=specification.basis,
            requirements=specification.requirements,
        )
    with pytest.raises(ValueError, match="overlap ambiguously"):
        PcbRequiredBoardOnlyReference(
            reference="H1",
            footprint=FOOTPRINT,
            basis="synthetic ambiguous slot map",
            holes=(
                specification.requirements[0].holes[0],
                PcbRequiredBoardOnlyHoleGeometry(
                    id="mount-slot-2",
                    shape="obround",
                    centerline_endpoints_nm=tuple(reversed(_ENDPOINTS)),
                    centerline_tolerance_nm=50_000,
                    drill_width_nm=2_000_000,
                    drill_width_tolerance_nm=25_000,
                ),
            ),
        )


def test_obround_map_digest_ignores_endpoint_order_but_binds_geometry() -> None:
    original = obround_requirement_map()
    reversed_map = obround_requirement_map(endpoints=tuple(reversed(_ENDPOINTS)))
    changed_width = obround_requirement_map(width_nm=2_100_000)

    assert required_board_only_reference_map_sha256(original) == (
        required_board_only_reference_map_sha256(reversed_map)
    )
    assert required_board_only_reference_map_sha256(original) != (
        required_board_only_reference_map_sha256(changed_width)
    )
