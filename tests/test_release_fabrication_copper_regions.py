"""Pure geometry checks for the bounded Gerber region profile."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_fabrication_copper_regions import (
    CopperRegion,
    GerberInputError,
    point_in_region,
    primitive_touches_region,
    regions_touch,
    validate_region_contours,
    validate_region_vertices,
)

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_PATH = Path("zone-hole.gbr")
_CUT_IN = (
    (0, 5),
    (0, 0),
    (20, 0),
    (20, 10),
    (0, 10),
    (0, 5),
    (5, 5),
    (5, 7),
    (10, 7),
    (10, 3),
    (5, 3),
    (5, 5),
)
_DOUBLE_CUT_IN = (
    (0, 5),
    (0, 0),
    (30, 0),
    (30, 20),
    (0, 20),
    (0, 15),
    (5, 15),
    (5, 17),
    (10, 17),
    (10, 13),
    (5, 13),
    (5, 15),
    (0, 15),
    (0, 5),
    (5, 5),
    (5, 7),
    (10, 7),
    (10, 3),
    (5, 3),
    (5, 5),
)
_CHAINED_CUT_IN = (
    (0, 5),
    (0, 0),
    (20, 0),
    (20, 10),
    (0, 10),
    (0, 5),
    (5, 5),
    (5, 7),
    (10, 7),
    (10, 5),
    (11, 5),
    (11, 7),
    (14, 7),
    (14, 3),
    (11, 3),
    (11, 5),
    (10, 5),
    (10, 3),
    (5, 3),
    (5, 5),
)


@dataclass(frozen=True)
class _Stroke:
    start2: tuple[int, int]
    end2: tuple[int, int]
    radius2: int = 0


def _region() -> CopperRegion:
    outer, holes = validate_region_contours((*_CUT_IN, _CUT_IN[0]), _PATH, 1)
    assert len(holes) == 1
    return CopperRegion("F.Cu", 0, "RETURN", outer, holes)


def test_linear_cut_in_splits_into_outer_contour_and_one_hole() -> None:
    outer, holes = validate_region_contours((*_CUT_IN, _CUT_IN[0]), _PATH, 1)

    assert outer == ((0, 0), (20, 0), (20, 10), (0, 10), (0, 5))
    assert len(holes) == 1
    assert holes[0] == ((5, 3), (5, 5), (5, 7), (10, 7), (10, 3))


def test_region_membership_respects_hole_and_outer_boundaries() -> None:
    region = _region()

    assert point_in_region((2, 5), region)
    assert point_in_region((0, 5), region)
    assert not point_in_region((7, 5), region)
    assert not point_in_region((5, 5), region)
    assert not point_in_region((5, 6), region)


def test_approximated_region_boundary_contacts_remain_uncertain() -> None:
    region = CopperRegion(
        "F.Cu",
        0,
        "RETURN",
        ((0, 0), (100, 0), (100, 100), (0, 100)),
        boundary_error2=2,
    )
    adjacent = CopperRegion("F.Cu", 0, "SIGNAL", ((100, 0), (200, 0), (200, 100), (100, 100)))

    assert point_in_region((1, 50), region) is None
    assert point_in_region((50, 50), region) is True
    assert point_in_region((-4, 50), region) is False
    assert primitive_touches_region(_Stroke((-2, 0), (102, 0)), region) is None
    assert regions_touch(region, adjacent) is None


def test_multiple_disjoint_cut_in_holes_remain_excluded_from_region() -> None:
    outer, holes = validate_region_contours((*_DOUBLE_CUT_IN, _DOUBLE_CUT_IN[0]), _PATH, 1)
    region = CopperRegion("F.Cu", 0, "RETURN", outer, holes)

    assert len(holes) == 2
    assert tuple(hole[0] for hole in holes) == ((5, 3), (5, 13))
    assert point_in_region((2, 10), region)
    assert not point_in_region((7, 5), region)
    assert not point_in_region((7, 15), region)
    assert not point_in_region((5, 15), region)
    assert point_in_region((20, 10), region)


def test_cut_in_tree_can_connect_a_hole_through_another_hole() -> None:
    outer, holes = validate_region_contours((*_CHAINED_CUT_IN, _CHAINED_CUT_IN[0]), _PATH, 1)
    region = CopperRegion("F.Cu", 0, "RETURN", outer, holes)

    assert len(holes) == 2
    assert not point_in_region((7, 5), region)
    assert not point_in_region((12, 5), region)


def test_primitives_in_hole_do_not_touch_copper_but_crossing_strokes_do() -> None:
    region = _region()

    assert not primitive_touches_region(_Stroke((6, 5), (9, 5)), region)
    assert primitive_touches_region(_Stroke((2, 5), (3, 5)), region)
    assert primitive_touches_region(_Stroke((2, 5), (8, 5)), region)
    assert primitive_touches_region(_Stroke((6, 5), (6, 5), radius2=1), region)


def test_region_contained_in_hole_does_not_touch_parent_region() -> None:
    parent = _region()
    inside_hole = CopperRegion("F.Cu", 0, "SIGNAL", ((6, 4), (9, 4), (9, 6), (6, 6)))
    in_copper = CopperRegion("F.Cu", 0, "SIGNAL", ((1, 4), (2, 4), (2, 6), (1, 6)))

    assert not regions_touch(parent, inside_hole)
    assert regions_touch(parent, in_copper)


def test_simple_linear_region_remains_supported_without_holes() -> None:
    vertices = validate_region_vertices(((0, 0), (20, 0), (20, 10), (0, 10), (0, 0)), _PATH, 1)

    assert vertices == ((0, 0), (20, 0), (20, 10), (0, 10))


def test_diagonal_cut_in_is_rejected_as_unsupported() -> None:
    malformed = tuple((6, 6) if point == (5, 5) else point for point in _CUT_IN)

    with pytest.raises(GerberInputError, match="not horizontal or vertical"):
        validate_region_contours((*malformed, malformed[0]), _PATH, 1)


def test_cut_in_with_triple_repeated_vertex_is_rejected() -> None:
    malformed = (*_CUT_IN, (5, 5), (0, 5))

    with pytest.raises(GerberInputError, match="repeated contour vertices"):
        validate_region_contours(malformed, _PATH, 1)


def test_hole_touching_outer_boundary_is_rejected() -> None:
    malformed = (
        (0, 5),
        (0, 0),
        (20, 0),
        (20, 10),
        (0, 10),
        (0, 5),
        (0, 5),
        (0, 3),
        (4, 3),
        (4, 7),
        (0, 7),
        (0, 5),
    )

    with pytest.raises(GerberInputError):
        validate_region_contours((*malformed, malformed[0]), _PATH, 1)
