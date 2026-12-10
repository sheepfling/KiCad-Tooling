"""Conservative closed-solid containment controls for assembly review."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.assembly_review_models import AssemblyPlacement
from kicad_tooling.hwrepo.assembly_solid_containment import assess_solid_containment
from tests.assembly_solid_fixture import box_triangles


def _placement() -> AssemblyPlacement:
    return AssemblyPlacement(
        source_frame="enclosure",
        target_frame="board",
        translation_mm=(0, 0, 0),
        rotation_xyzw=(0, 0, 0, 1),
    )


def _board(
    z: float, *, lower_xy: float = 0.25, upper_xy: float = 0.75
) -> tuple[tuple[tuple[float, float, float], ...], ...]:
    return (
        (
            (lower_xy, lower_xy, z),
            (upper_xy, lower_xy, z),
            (upper_xy, upper_xy, z),
        ),
        (
            (lower_xy, lower_xy, z),
            (upper_xy, upper_xy, z),
            (lower_xy, upper_xy, z),
        ),
    )


def _assess(board_z: float, enclosure: tuple) -> str:
    result = assess_solid_containment(
        _board(board_z),
        enclosure,
        board_unit="mm",
        enclosure_unit="mm",
        placement=_placement(),
    )
    return result.status


def test_classifies_board_inside_material_and_outside_solid() -> None:
    cube = box_triangles((0, 0, 0), (1, 1, 1))
    inside = assess_solid_containment(
        _board(0.5), cube, board_unit="mm", enclosure_unit="mm", placement=_placement()
    )
    outside = assess_solid_containment(
        _board(1.5), cube, board_unit="mm", enclosure_unit="mm", placement=_placement()
    )
    assert inside.status == "BOARD_INSIDE_SOLID"
    assert inside.enclosure_components == 1 and inside.board_components == 1
    assert outside.status == "BOARD_OUTSIDE_SOLID"


def test_hollow_shell_orientation_distinguishes_cavity_from_material() -> None:
    shell = (
        *box_triangles((0, 0, 0), (2, 2, 2)),
        *box_triangles((0.5, 0.5, 0.5), (1.5, 1.5, 1.5), reverse=True),
    )
    hollow = assess_solid_containment(
        _board(1.0, lower_xy=0.75, upper_xy=1.25),
        shell,
        board_unit="mm",
        enclosure_unit="mm",
        placement=_placement(),
    )
    wall = assess_solid_containment(
        _board(0.25, lower_xy=0.75, upper_xy=1.25),
        shell,
        board_unit="mm",
        enclosure_unit="mm",
        placement=_placement(),
    )
    assert hollow.status == "BOARD_OUTSIDE_SOLID"
    assert wall.status == "BOARD_INSIDE_SOLID"


def test_open_or_inconsistently_oriented_mesh_is_unassessed() -> None:
    cube = box_triangles((0, 0, 0), (1, 1, 1))
    with pytest.raises(ValueError, match="open or non-manifold"):
        _assess(0.5, cube[:-2])
    reversed_face = (cube[0][0], cube[0][2], cube[0][1])
    with pytest.raises(ValueError, match="consistent edge orientation"):
        _assess(0.5, (reversed_face, *cube[1:]))


def test_overlapping_shells_are_rejected_as_self_intersecting() -> None:
    overlapping = (
        *box_triangles((0, 0, 0), (1, 1, 1)),
        *box_triangles((0.6, 0.6, 0.6), (1.6, 1.6, 1.6)),
    )
    with pytest.raises(ValueError, match="intersecting non-adjacent triangles"):
        _assess(0.5, overlapping)


def test_nested_same_orientation_shells_are_ambiguous() -> None:
    nested = (
        *box_triangles((0, 0, 0), (2, 2, 2)),
        *box_triangles((0.5, 0.5, 0.5), (1.5, 1.5, 1.5)),
    )
    board = _board(1.0, lower_xy=0.75, upper_xy=1.25)
    with pytest.raises(ValueError, match="winding number is ambiguous"):
        assess_solid_containment(
            board, nested, board_unit="mm", enclosure_unit="mm", placement=_placement()
        )
