"""Authored box clearance from verified board mesh and assembly placement."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.assembly_clearance_geometry import measure_free_space_box
from kicad_tooling.hwrepo.assembly_clearance_models import (
    AssemblyFreeSpaceBox,
)
from kicad_tooling.hwrepo.assembly_mesh_surfaces import compare_mesh_surfaces
from kicad_tooling.hwrepo.assembly_review_models import (
    AssemblyPlacement,
)
from kicad_tooling.hwrepo.three_d_glb import mesh_triangles, mesh_vertices

pytestmark = pytest.mark.template_checkout

from tests.assembly_clearance_test_support import BOARD, ENCLOSURE, _box, _edited_board_glb


def test_mesh_vertices_and_signed_box_margins() -> None:
    vertices = mesh_vertices(BOARD)
    assert len(vertices) == 4
    assert {point[0] for point in vertices} == {-1.0, 1.0}
    placement = AssemblyPlacement(
        source_frame="enclosure-local",
        target_frame="board-export",
        translation_mm=(12.0, -4.0, 2.0),
        rotation_xyzw=(0.0, 0.0, 0.0, 1.0),
    )
    clear = measure_free_space_box(
        vertices,
        board_unit="mm",
        enclosure_unit="m",
        placement=placement,
        free_space=_box(),
        required_margin_mm=0.4,
    )
    assert clear.status == "CLEAR_WITHIN_BOX"
    assert clear.minimum_margin_mm == pytest.approx(0.5)
    assert clear.face_margins_mm["z_max"] == pytest.approx(0.5)
    tight = measure_free_space_box(
        vertices,
        board_unit="mm",
        enclosure_unit="m",
        placement=placement,
        free_space=_box(z_max=-0.00145),
        required_margin_mm=0.4,
    )
    assert tight.status == "LOW_CLEARANCE"
    assert tight.minimum_margin_mm == pytest.approx(0.05)
    interference = measure_free_space_box(
        vertices,
        board_unit="mm",
        enclosure_unit="m",
        placement=placement,
        free_space=_box(x_max=-0.012),
        required_margin_mm=0.4,
    )
    assert interference.status == "BOX_INTERFERENCE"
    assert interference.face_margins_mm["x_max"] == pytest.approx(-1.0)


def test_mesh_vertices_follow_scene_transform_and_referenced_indices(tmp_path: Path) -> None:
    translated = mesh_vertices(_edited_board_glb(tmp_path, "translated"))
    assert {point[0] for point in translated} == {2.0, 4.0}
    assert {point[1] for point in translated} == {4.0}
    assert len(mesh_vertices(_edited_board_glb(tmp_path, "unreferenced"))) == 3
    with pytest.raises(ValueError, match="unsupported"):
        mesh_vertices(_edited_board_glb(tmp_path, "sparse"))
    with pytest.raises(ValueError, match="unassessed geometry encoding"):
        mesh_vertices(_edited_board_glb(tmp_path, "buffer_extension"))


def test_box_margin_applies_inverse_enclosure_to_board_rotation() -> None:
    placement = AssemblyPlacement(
        source_frame="enclosure-local",
        target_frame="board-export",
        translation_mm=(0, 0, 0),
        rotation_xyzw=(0, 0, 2**-0.5, 2**-0.5),
    )
    box = AssemblyFreeSpaceBox(
        lower=(-0.5, -1.5, -0.5),
        upper=(0.5, -0.5, 0.5),
        basis="One board point rotated into the enclosure frame",
    )
    result = measure_free_space_box(
        ((1, 0, 0),),
        board_unit="mm",
        enclosure_unit="mm",
        placement=placement,
        free_space=box,
        required_margin_mm=0.4,
    )
    assert result.status == "CLEAR_WITHIN_BOX"
    assert result.minimum_margin_mm == pytest.approx(0.5)


def test_mesh_surfaces_measure_separation_and_crossing() -> None:
    board = mesh_triangles(BOARD)
    enclosure = mesh_triangles(ENCLOSURE)
    separate = compare_mesh_surfaces(
        board,
        enclosure,
        board_unit="mm",
        enclosure_unit="m",
        placement=AssemblyPlacement(
            source_frame="enclosure-local",
            target_frame="board-export",
            translation_mm=(0, 4, 0),
            rotation_xyzw=(0, 0, 0, 1),
        ),
    )
    assert separate.status == "SEPARATED"
    assert separate.minimum_gap_mm == pytest.approx(4.0)
    crossing = compare_mesh_surfaces(
        board,
        enclosure,
        board_unit="mm",
        enclosure_unit="m",
        placement=AssemblyPlacement(
            source_frame="enclosure-local",
            target_frame="board-export",
            translation_mm=(0, 0, 0),
            rotation_xyzw=(0, 0, 2**-0.5, 2**-0.5),
        ),
    )
    assert crossing.status == "INTERSECTING"
    assert crossing.minimum_gap_mm == 0
    assert crossing.first_intersection is not None


def test_mesh_surfaces_keep_coplanar_disjoint_triangles_separate() -> None:
    placement = AssemblyPlacement(
        source_frame="enclosure-local",
        target_frame="board-export",
        translation_mm=(0, 0, 0),
        rotation_xyzw=(0, 0, 0, 1),
    )
    first = (((0, 0, 0), (1, 0, 0), (0, 1, 0)),)
    second = (((2, 0, 0), (3, 0, 0), (2, 1, 0)),)
    result = compare_mesh_surfaces(
        first,
        second,
        board_unit="mm",
        enclosure_unit="mm",
        placement=placement,
    )
    assert result.status == "SEPARATED"
    assert result.minimum_gap_mm == pytest.approx(1.0)
