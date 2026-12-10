"""Fault/control regressions for source-attributed Gerber copper regions."""

from __future__ import annotations

import math
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest
from shapely.geometry import Point

from kicad_tooling.hwrepo.pcb_gerber_x2_errors import IncompleteGerberEvidence
from kicad_tooling.hwrepo.pcb_gerber_x2_feature_geometry import read_x2_copper_layer
from kicad_tooling.hwrepo.pcb_gerber_x2_region_geometry import region_primitive_geometries
from kicad_tooling.hwrepo.pcb_gerber_x2_regions import region_object_attributes

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

FIXTURE = (
    Path(__file__).parent / "fixtures" / "pcb-export-connectivity" / "curved-region-x2-net.gtl"
)
CUT_IN_FIXTURE = FIXTURE.parent / "cut-in-hole-x2.gtl"
MULTI_CUT_IN_FIXTURE = FIXTURE.parent / "cut-in-multiple-horizontal-holes-x2.gtl"
FILE_FUNCTION = ("Copper", "L1", "Top")


def _arc_region(radius: float = 10.0) -> object:
    arc_poly = import_module("gerbonara.graphic_primitives").ArcPoly
    return arc_poly(
        [(radius, 0.0), (0.0, radius), (radius, 0.0)],
        [(False, (0.0, 0.0)), None, None],
    )


def test_curved_region_recovers_net_and_bounds_quarter_circle_geometry() -> None:
    layer = read_x2_copper_layer(FIXTURE, FILE_FUNCTION)
    feature = layer.features[0]
    expected_area = math.pi * 10**2 / 4 - 10**2 / 2

    assert layer.source_sha256 == sha256(FIXTURE.read_bytes()).hexdigest()
    assert feature.net == "REGION_NET"
    assert feature.pad is None
    assert feature.aperture_function is None
    assert feature.definite_geometry is not None
    assert feature.definite_geometry.area <= expected_area <= feature.geometry.area
    assert feature.geometry.covers(Point(6, 6))
    repeated = read_x2_copper_layer(FIXTURE, FILE_FUNCTION)
    assert repeated.features[0].geometry.wkb == feature.geometry.wkb
    assert repeated.features[0].definite_geometry is not None
    assert repeated.features[0].definite_geometry.wkb == feature.definite_geometry.wkb


def test_straight_region_has_exact_geometry_without_approximation() -> None:
    arc_poly = import_module("gerbonara.graphic_primitives").ArcPoly
    region = arc_poly(
        [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (0.0, 0.0)],
        [None, None, None, None],
    )

    definite, outer, segments = region_primitive_geometries(region)

    assert segments == 0
    assert definite.area == outer.area == 100
    assert definite.wkb == outer.wkb


def test_cut_in_fixture_recovers_hole_area_and_net_identity() -> None:
    layer = read_x2_copper_layer(CUT_IN_FIXTURE, FILE_FUNCTION)
    assert layer.source_sha256 == sha256(CUT_IN_FIXTURE.read_bytes()).hexdigest()
    assert len(layer.features) == 1
    feature = layer.features[0]

    assert feature.net == "RETURN_A"
    assert feature.geometry.area == 82
    assert feature.geometry.covers(Point(1, 5))
    assert not feature.geometry.covers(Point(5, 5))


def test_cut_in_fixture_supports_multiple_same_direction_holes() -> None:
    layer = read_x2_copper_layer(MULTI_CUT_IN_FIXTURE, FILE_FUNCTION)
    assert len(layer.features) == 1
    feature = layer.features[0]

    assert feature.net == "RETURN_A"
    assert feature.geometry.area == 364
    assert feature.geometry.covers(Point(1, 10))
    assert not feature.geometry.covers(Point(5, 5))
    assert not feature.geometry.covers(Point(5, 15))


def test_cut_in_region_rejects_mixed_bridge_orientations() -> None:
    def line(start: tuple[float, float], end: tuple[float, float]) -> tuple[object, ...]:
        return start, end, (None, (None, None))

    points = (
        ((0, 5), (2, 5)),
        ((2, 5), (3, 4)),
        ((3, 4), (4, 5)),
        ((4, 5), (3, 6)),
        ((3, 6), (2, 5)),
        ((2, 5), (0, 5)),
        ((0, 5), (0, 10)),
        ((0, 10), (7, 10)),
        ((7, 10), (7, 8)),
        ((7, 8), (8, 6)),
        ((8, 6), (7, 4)),
        ((7, 4), (6, 6)),
        ((6, 6), (7, 8)),
        ((7, 8), (7, 10)),
        ((7, 10), (10, 10)),
        ((10, 10), (10, 0)),
        ((10, 0), (0, 0)),
        ((0, 0), (0, 5)),
    )
    region = SimpleNamespace(segments=tuple(line(start, end) for start, end in points))

    with pytest.raises(IncompleteGerberEvidence, match="same direction"):
        region_primitive_geometries(region)


def test_cut_in_controls_reject_invalid_hole_winding_and_mixed_axes(tmp_path: Path) -> None:
    source = CUT_IN_FIXTURE.read_text(encoding="ascii")
    wrong_winding = source.replace(
        "X05000000Y02000000D01*\n"
        "X08000000Y05000000D01*\n"
        "X05000000Y08000000D01*\n"
        "X02000000Y05000000D01*",
        "X05000000Y08000000D01*\n"
        "X08000000Y05000000D01*\n"
        "X05000000Y02000000D01*\n"
        "X02000000Y05000000D01*",
        1,
    )
    wrong_winding_path = tmp_path / "wrong-hole-winding.gtl"
    wrong_winding_path.write_text(wrong_winding, encoding="ascii")
    with pytest.raises(IncompleteGerberEvidence, match="wrong direction"):
        read_x2_copper_layer(wrong_winding_path, FILE_FUNCTION)

    diagonal_cut_in = source.replace(
        "X02000000Y05000000D01*\nX05000000Y02000000D01*",
        "X02000000Y04000000D01*\nX05000000Y02000000D01*",
        1,
    ).replace(
        "X05000000Y08000000D01*\nX02000000Y05000000D01*\nX00000000Y05000000D01*",
        "X05000000Y08000000D01*\nX02000000Y04000000D01*\nX00000000Y05000000D01*",
        1,
    )
    diagonal_cut_in_path = tmp_path / "diagonal-cut-in.gtl"
    diagonal_cut_in_path.write_text(diagonal_cut_in, encoding="ascii")
    with pytest.raises(IncompleteGerberEvidence, match="horizontal or vertical"):
        read_x2_copper_layer(diagonal_cut_in_path, FILE_FUNCTION)


def test_region_contour_requires_contiguous_segments_and_explicit_closure() -> None:
    open_region = SimpleNamespace(
        segments=(
            ((0.0, 0.0), (10.0, 0.0), (None, (None, None))),
            ((10.0, 0.0), (10.0, 10.0), (None, (None, None))),
            ((10.0, 10.0), (0.0, 10.0), (None, (None, None))),
            ((0.0, 10.0), (0.0, 1.0), (None, (None, None))),
        )
    )
    with pytest.raises(IncompleteGerberEvidence, match="not explicitly closed"):
        region_primitive_geometries(open_region)

    disconnected_region = SimpleNamespace(
        segments=(
            ((0.0, 0.0), (10.0, 0.0), (None, (None, None))),
            ((10.0, 0.1), (10.0, 10.0), (None, (None, None))),
            ((10.0, 10.0), (0.0, 10.0), (None, (None, None))),
            ((0.0, 10.0), (0.0, 0.0), (None, (None, None))),
        )
    )
    with pytest.raises(IncompleteGerberEvidence, match="segments are disconnected"):
        region_primitive_geometries(disconnected_region)


def test_region_attribute_recovery_tracks_order_and_explicit_deletion() -> None:
    source = """%FSLAX36Y36*%
%TO.N,FIRST*%
G36*
X000000Y000000D02*
X100000Y000000D01*
X100000Y100000D01*
X000000Y100000D01*
X000000Y000000D01*
G37*
%TD.N*%
%TO.N,SECOND*%
G36*
X000000Y000000D02*
X000000Y100000D01*
X100000Y100000D01*
X100000Y000000D01*
X000000Y000000D01*
G37*
"""

    assert region_object_attributes(source, 2) == (
        {".N": ("FIRST",)},
        {".N": ("SECOND",)},
    )


@pytest.mark.parametrize(
    "format_and_contour",
    (
        """%FSLAX36Y36*%
X00000000Y00000000D02*
X10000000Y00000000D01*
X10000000Y10000000D01*
X00000000Y10000000D01*
X00000000Y00000000D01*
""",
        """%FSTAX36Y36*%
X0Y0D02*
X01Y0D01*
X01Y01D01*
X0Y01D01*
X0Y0D01*
""",
    ),
    ids=("leading-zero-absolute", "trailing-zero-absolute"),
)
def test_region_closure_tracks_supported_coordinate_encodings(
    tmp_path: Path,
    format_and_contour: str,
) -> None:
    format_command, contour = format_and_contour.split("*%\n", 1)
    source = (
        f"{format_command}*%\n"
        "%MOMM*%\n"
        "%TF.FileFunction,Copper,L1,Top*%\n"
        "%TF.FilePolarity,Positive*%\n"
        "%TO.N,ENCODED*%\n"
        f"G36*\n{contour}G37*\nM02*\n"
    )
    path = tmp_path / "coordinate-encoding-control.gtl"
    path.write_text(source, encoding="ascii")

    layer = read_x2_copper_layer(path, FILE_FUNCTION)

    assert layer.features[0].net == "ENCODED"
    assert layer.features[0].geometry.area == 100
    assert layer.features[0].geometry.bounds == (0.0, 0.0, 10.0, 10.0)


def test_incremental_region_coordinates_fail_closed(tmp_path: Path) -> None:
    source = FIXTURE.read_text(encoding="ascii").replace("%FSLAX36Y36*%", "%FSTIX36Y36*%", 1)
    path = tmp_path / "incremental-region.gtl"
    path.write_text(source, encoding="ascii")

    with pytest.raises(IncompleteGerberEvidence, match="Incremental Gerber coordinates"):
        read_x2_copper_layer(path, FILE_FUNCTION)


def test_incremental_copper_without_regions_fails_closed(tmp_path: Path) -> None:
    source_path = FIXTURE.parent / "nettie-baseline-fcu.gtl"
    source = source_path.read_text(encoding="ascii").replace("%FSLAX46Y46*%", "%FSLIX46Y46*%", 1)
    path = tmp_path / "incremental-copper.gtl"
    path.write_text(source, encoding="ascii")

    with pytest.raises(IncompleteGerberEvidence, match="Incremental Gerber coordinates"):
        read_x2_copper_layer(path, FILE_FUNCTION)


def test_parser_aligns_multiple_region_attributes_across_an_interleaved_line(
    tmp_path: Path,
) -> None:
    source = FIXTURE.read_text(encoding="ascii").replace(
        "%ADD10C,0.100*%\n%TA.AperFunction,Conductor*%\n",
        "%TA.AperFunction,Conductor*%\n%ADD10C,0.100*%\n",
        1,
    )
    inserted = """%TD.N*%
%TO.N,BRIDGE_NET*%
D10*
G01*
X15000000Y00000000D02*
X16000000Y00000000D01*
%TD.N*%
%TO.N,SECOND_REGION*%
G36*
X20000000Y00000000D02*
X30000000Y00000000D01*
X30000000Y10000000D01*
X20000000Y10000000D01*
X20000000Y00000000D01*
G37*
%TD*%
"""
    multi_region = tmp_path / "multiple-attributed-regions.gtl"
    multi_region.write_text(source.replace("M02*", inserted + "M02*", 1), encoding="ascii")

    layer = read_x2_copper_layer(multi_region, FILE_FUNCTION)

    assert tuple((feature.net, feature.aperture_function) for feature in layer.features) == (
        ("REGION_NET", None),
        ("BRIDGE_NET", "Conductor"),
        ("SECOND_REGION", None),
    )
    assert layer.features[0].geometry.area < layer.features[2].geometry.area
    assert layer.features[2].geometry.area == 100


def test_parser_aligns_attributes_across_contours_in_one_region_statement(
    tmp_path: Path,
) -> None:
    source = FIXTURE.read_text(encoding="ascii")
    second_contour = """X20000000Y00000000D02*
X30000000Y00000000D01*
X30000000Y10000000D01*
X20000000Y10000000D01*
X20000000Y00000000D01*
"""
    source = source.replace("G37*", second_contour + "G37*", 1)
    multi_contour = tmp_path / "multiple-contours-one-region.gtl"
    multi_contour.write_text(source, encoding="ascii")

    layer = read_x2_copper_layer(multi_contour, FILE_FUNCTION)

    assert tuple(feature.net for feature in layer.features) == (
        "REGION_NET",
        "REGION_NET",
    )
    assert all(feature.aperture_function is None for feature in layer.features)
    assert layer.features[1].geometry.area == 100
    assert layer.features[1].geometry.covers(Point(25, 5))


def test_missing_or_mutating_region_identity_fails_closed(tmp_path: Path) -> None:
    source = FIXTURE.read_text(encoding="ascii")
    missing_net = tmp_path / "region-without-net.gtl"
    missing_net.write_text(source.replace("%TO.N,REGION_NET*%", "", 1), encoding="ascii")
    with pytest.raises(IncompleteGerberEvidence, match="no unique net attribute"):
        read_x2_copper_layer(missing_net, FILE_FUNCTION)

    changed_inside_region = tmp_path / "region-with-changing-net.gtl"
    changed_inside_region.write_text(
        source.replace("G36*", "G36*\n%TO.N,OTHER_NET*%", 1),
        encoding="ascii",
    )
    with pytest.raises(IncompleteGerberEvidence, match="change inside a copper region"):
        read_x2_copper_layer(changed_inside_region, FILE_FUNCTION)

    open_contour = tmp_path / "region-without-explicit-closure.gtl"
    open_contour.write_text(
        source.replace("X10000000Y00000000D01*\nG37*", "G37*", 1),
        encoding="ascii",
    )
    with pytest.raises(IncompleteGerberEvidence, match="does not explicitly close"):
        read_x2_copper_layer(open_contour, FILE_FUNCTION)


def test_contour_attribute_count_must_match_parsed_region_objects() -> None:
    source = FIXTURE.read_text(encoding="ascii")
    second_contour = """X20000000Y00000000D02*
X30000000Y00000000D01*
X30000000Y10000000D01*
X20000000Y10000000D01*
X20000000Y00000000D01*
"""
    multiple_contours = source.replace("G37*", second_contour + "G37*", 1)
    assert region_object_attributes(multiple_contours, 2) == (
        {".N": ("REGION_NET",)},
        {".N": ("REGION_NET",)},
    )
    with pytest.raises(IncompleteGerberEvidence, match="identity count"):
        region_object_attributes(multiple_contours, 1)
    with pytest.raises(IncompleteGerberEvidence, match="identity count"):
        region_object_attributes(source, 2)


def test_region_arc_tessellation_limit_fails_closed() -> None:
    with pytest.raises(IncompleteGerberEvidence, match="tessellation limit"):
        region_primitive_geometries(_arc_region(1_000_000))
