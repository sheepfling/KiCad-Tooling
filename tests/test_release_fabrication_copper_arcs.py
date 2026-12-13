"""Conservative X2 circular-arc stroke review and fail-closed boundaries."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_fabrication_copper_arcs import (
    GerberArc,
    arc_polyline,
    arc_stroke_contact,
    arc_stroke_region_contact,
)
from kicad_tooling.hwrepo.release_fabrication_copper_geometry import (
    CopperPrimitive,
    copper_shapes_touch,
    parse_copper_gerber,
)
from kicad_tooling.hwrepo.release_fabrication_copper_regions import (
    CopperRegion,
    GerberInputError,
)
from kicad_tooling.hwrepo.release_fabrication_copper_review import (
    review_fabrication_copper_connectivity,
)

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review"
_ARC_BLOCK = "G75*\nG03*\nX9000000Y-7500000I3250000J750000D01*\nG01*\n"


def _copy_review_fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    paths = (
        tmp_path / "board-F_Cu.gbr",
        tmp_path / "board-B_Cu.gbr",
        tmp_path / "board.d356",
    )
    sources = (
        _FIXTURES / "board-F_Cu.gbr",
        _FIXTURES / "board-B_Cu.gbr",
        _FIXTURES / "board.d356",
    )
    for source, target in zip(sources, paths, strict=True):
        target.write_bytes(source.read_bytes())
    return paths


def _review(paths: tuple[Path, Path, Path]):
    return review_fabrication_copper_connectivity(
        paths[:2],
        paths[2],
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def _with_arc(fcu: Path) -> None:
    original = fcu.read_text(encoding="ascii")
    straight = "X5000000Y-5000000D02*\nX9000000Y-7500000D01*\n"
    assert original.count(straight) == 1
    fcu.write_text(original.replace(straight, "X5000000Y-5000000D02*\n" + _ARC_BLOCK, 1))


def test_arc_stroke_matches_native_copper_and_missing_arc_is_reviewed(tmp_path: Path) -> None:
    paths = _copy_review_fixture(tmp_path)
    _with_arc(paths[0])

    parsed = parse_copper_gerber(paths[0])
    arc_primitives = tuple(
        primitive for primitive in parsed.primitives if primitive.arc is not None
    )
    assert len(arc_primitives) == 1
    assert arc_primitives[0].arc == GerberArc((16_500_000, -8_500_000), clockwise=False)
    assert _review(paths).status == "MATCHED"

    original = paths[0].read_text(encoding="ascii")
    assert original.count(_ARC_BLOCK) == 1
    paths[0].write_text(original.replace(_ARC_BLOCK, "", 1), encoding="ascii")
    fault = _review(paths)

    assert fault.status == "REVIEW"
    assert [finding.code for finding in fault.findings] == ["OPEN_NET_COMPONENTS"]
    assert fault.findings[0].nets == ("RETURN_A",)


def test_arc_requires_explicit_g75_multi_quadrant_mode(tmp_path: Path) -> None:
    paths = _copy_review_fixture(tmp_path)
    _with_arc(paths[0])
    source = paths[0].read_text(encoding="ascii")
    paths[0].write_text(source.replace("G75*\n", "", 1), encoding="ascii")

    report = _review(paths)

    assert report.status == "REVIEW"
    assert report.findings[0].code == "UNSUPPORTED_EVIDENCE"
    assert "lacks G75 multi-quadrant mode" in report.findings[0].message


def test_bounded_arc_inside_a_region_is_reviewed_against_terminal_connectivity(
    tmp_path: Path,
) -> None:
    zone_fcu = _FIXTURES / "zone/board-F_Cu.gbr"
    source = zone_fcu.read_text(encoding="ascii")
    lines = "G01*\nX19988614Y-73658D01*\nX20000000Y-126000D01*\n"
    arc = "G75*\nG02*\nX20000000Y-126000I-68121J-105998D01*\nG01*\n"
    assert lines in source
    path = tmp_path / "zone-F_Cu.gbr"
    path.write_text(source.replace(lines, arc, 1), encoding="ascii")

    parsed = parse_copper_gerber(path)
    report = review_fabrication_copper_connectivity(
        (path, _FIXTURES / "zone/board-B_Cu.gbr"),
        _FIXTURES / "zone/board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )

    assert parsed.regions[0].boundary_error2 == 24
    assert parsed.regions[0].holes2 == ()
    assert len(parsed.regions[0].vertices2) < 512
    assert report.status == "MATCHED"
    assert report.scope == "positive_x2_circular_primitives_and_bounded_arc_regions"


def test_curved_outer_contour_preserves_a_linear_cut_in_hole(tmp_path: Path) -> None:
    source = (_FIXTURES / "zone-hole/board-F_Cu.gbr").read_text(encoding="ascii")
    lines = "G01*\nX19988614Y-73658D01*\nX20000000Y-126000D01*\n"
    arc = "G75*\nG02*\nX20000000Y-126000I-68121J-105998D01*\nG01*\n"
    path = tmp_path / "zone-with-arc.gbr"
    assert lines in source
    path.write_text(source.replace(lines, arc, 1), encoding="ascii")

    parsed = parse_copper_gerber(path)
    report = review_fabrication_copper_connectivity(
        (path, _FIXTURES / "zone-hole/board-B_Cu.gbr"),
        _FIXTURES / "zone-hole/board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )

    assert len(parsed.regions[0].holes2) == 1
    assert parsed.regions[0].boundary_error2 == 24
    assert report.status == "MATCHED"


def test_curved_cut_in_hole_matches_the_bounded_native_geometry(tmp_path: Path) -> None:
    source = (_FIXTURES / "zone-hole/board-F_Cu.gbr").read_text(encoding="ascii")
    lines = (
        "X10446542Y-5544114D01*\nX10544114Y-5446542D01*\n"
        "X10620775Y-5331811D01*\nX10673580Y-5204328D01*\n"
    )
    arc = "G75*\nG03*\nX10673580Y-5204328I-331811J620775D01*\nG01*\n"
    path = tmp_path / "zone-with-curved-hole.gbr"
    assert source.count(lines) == 1
    path.write_text(source.replace(lines, arc, 1), encoding="ascii")

    parsed = parse_copper_gerber(path)
    report = review_fabrication_copper_connectivity(
        (path, _FIXTURES / "zone-hole/board-B_Cu.gbr"),
        _FIXTURES / "zone-hole/board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )

    assert len(parsed.regions[0].holes2) == 1
    assert parsed.regions[0].boundary_error2 == 24
    assert report.status == "MATCHED"


def test_curved_hole_attached_to_cut_in_seam_remains_unsupported(tmp_path: Path) -> None:
    source = (_FIXTURES / "zone-hole/board-F_Cu.gbr").read_text(encoding="ascii")
    lines = (
        "X9326420Y-5204328D01*\nX9379225Y-5331811D01*\n"
        "X9430447Y-5408471D01*\nX9455885Y-5446541D01*\n"
    )
    arc = "G75*\nG03*\nX9455885Y-5446541I700500J68993D01*\nG01*\n"
    path = tmp_path / "zone-with-ambiguous-curved-hole.gbr"
    assert source.count(lines) == 1
    path.write_text(source.replace(lines, arc, 1), encoding="ascii")

    with pytest.raises(GerberInputError, match="another region boundary"):
        parse_copper_gerber(path)


def test_arc_polyline_has_exact_endpoints_and_bounded_chords() -> None:
    arc = GerberArc(center2=(10_000_000, 0), clockwise=True)
    approximation = arc_polyline((0, 0), (20_000_000, 0), arc)

    assert approximation.points2[0] == (0, 0)
    assert approximation.points2[-1] == (20_000_000, 0)
    assert len(approximation.points2) > 3
    assert approximation.error2 <= 24


def test_arc_polyline_supports_a_coarser_explicit_error_bound() -> None:
    arc = GerberArc(center2=(0, 0), clockwise=False)
    precise = arc_polyline((350_000, 0), (-350_000, 0), arc)
    bounded = arc_polyline(
        (350_000, 0),
        (-350_000, 0),
        arc,
        max_chord_error2=500,
    )

    assert bounded.points2[0] == (350_000, 0)
    assert bounded.points2[-1] == (-350_000, 0)
    assert len(bounded.points2) < len(precise.points2)
    assert bounded.error2 == 504


def test_full_circle_arc_is_supported_and_returns_to_its_start() -> None:
    start = (10_000_000, 0)
    approximation = arc_polyline(start, start, GerberArc((0, 0), clockwise=False))

    assert len(approximation.points2) > 4
    assert approximation.points2[0] == approximation.points2[-1] == start


def test_unstable_or_inconsistent_arc_geometry_is_rejected() -> None:
    with pytest.raises(GerberInputError, match="radii do not agree"):
        arc_polyline((10_000_000, 0), (10_000_000, 10_000_000), GerberArc((0, 0), True))
    with pytest.raises(GerberInputError, match="2 um stability bound"):
        arc_polyline((1_000, 0), (999, 10), GerberArc((0, 0), True))
    with pytest.raises(GerberInputError, match="2 um stability bound"):
        arc_polyline((100, 0), (100, 0), GerberArc((0, 0), True))
    with pytest.raises(GerberInputError, match="chord error must be positive"):
        arc_polyline((0, 0), (10_000, 0), GerberArc((5_000, 0), True), max_chord_error2=0)


def test_arc_contact_detects_clear_join_gap_and_uncertain_band() -> None:
    arc = GerberArc(center2=(10_000_000, 0), clockwise=True)
    contact = arc_stroke_contact(
        (0, 0),
        (20_000_000, 0),
        arc,
        300_000,
        (0, 0),
        (0, 0),
        None,
        300_000,
    )
    separate = arc_stroke_contact(
        (0, 0),
        (20_000_000, 0),
        arc,
        300_000,
        (30_000_000, 20_000_000),
        (40_000_000, 20_000_000),
        None,
        300_000,
    )
    uncertain = arc_stroke_contact(
        (0, 0),
        (20_000_000, 0),
        arc,
        100_000,
        (9_999_000, 10_200_012),
        (10_001_000, 10_200_012),
        None,
        100_000,
    )

    assert contact is True
    assert separate is False
    assert uncertain is None


def test_arc_pair_operation_limit_becomes_uncertain_review() -> None:
    first_arc = CopperPrimitive(
        "F.Cu",
        1,
        "ARC_A",
        "Conductor",
        (20_000_000, 0),
        (20_000_000, 0),
        300_000,
        False,
        GerberArc((0, 0), clockwise=False),
    )
    second_arc = CopperPrimitive(
        "F.Cu",
        1,
        "ARC_B",
        "Conductor",
        (20_000_000, 0),
        (20_000_000, 0),
        300_000,
        False,
        GerberArc((0, 0), clockwise=True),
    )

    assert copper_shapes_touch(first_arc, second_arc) is None


def test_arc_region_contact_uses_swept_path_not_full_circle_bounds() -> None:
    arc = CopperPrimitive(
        "F.Cu",
        1,
        "ARC_NET",
        "Conductor",
        (0, 0),
        (20_000_000, 0),
        300_000,
        False,
        GerberArc((10_000_000, 0), clockwise=True),
    )
    region = CopperRegion(
        "F.Cu",
        1,
        "ZONE_NET",
        (
            (9_000_000, -11_000_000),
            (11_000_000, -11_000_000),
            (11_000_000, -9_000_000),
            (9_000_000, -9_000_000),
        ),
    )

    touching_region = CopperRegion(
        "F.Cu",
        1,
        "ZONE_NET",
        (
            (9_000_000, 9_000_000),
            (11_000_000, 9_000_000),
            (11_000_000, 11_000_000),
            (9_000_000, 11_000_000),
        ),
    )

    assert copper_shapes_touch(arc, region) is False
    assert copper_shapes_touch(arc, touching_region) is True


def test_arc_region_contact_band_is_reviewed_as_uncertain() -> None:
    arc = CopperPrimitive(
        "F.Cu",
        1,
        "ARC_NET",
        "Conductor",
        (0, 0),
        (20_000_000, 0),
        300_000,
        False,
        GerberArc((10_000_000, 0), clockwise=True),
    )
    region = CopperRegion(
        "F.Cu",
        1,
        "ZONE_NET",
        (
            (9_999_000, 10_000_000 + 300_012),
            (10_001_000, 10_000_000 + 300_012),
            (10_001_000, 10_000_000 + 302_012),
            (9_999_000, 10_000_000 + 302_012),
        ),
    )

    assert copper_shapes_touch(arc, region) is None


def test_arc_region_operation_limit_becomes_uncertain_review() -> None:
    points = (
        *((x, 0) for x in range(129)),
        *((128, y) for y in range(1, 129)),
        *((x, 128) for x in range(127, -1, -1)),
        *((0, y) for y in range(127, 0, -1)),
    )
    region = CopperRegion("F.Cu", 1, "ZONE_NET", points)
    start = (20_000_000, 0)
    arc = GerberArc((0, 0), clockwise=False)

    assert len(points) == 512
    assert arc_stroke_region_contact(start, start, arc, 300_000, region) is None
