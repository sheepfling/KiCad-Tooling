"""Fault/control regressions for bounded source-attributed Gerber arc geometry."""

from __future__ import annotations

import math
from hashlib import sha256
from importlib import import_module
from pathlib import Path

import pytest
from shapely.geometry import Point

from kicad_tooling.hwrepo import pcb_gerber_x2_feature_geometry as x2_geometry
from kicad_tooling.hwrepo.pcb_gerber_x2_arc_geometry import arc_primitive_geometries
from kicad_tooling.hwrepo.pcb_gerber_x2_errors import IncompleteGerberEvidence
from kicad_tooling.hwrepo.pcb_gerber_x2_feature_geometry import read_x2_copper_layer

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

FIXTURE = (
    Path(__file__).parent / "fixtures" / "pcb-export-connectivity" / "arc-quarter-circle-fcu.gtl"
)
FILE_FUNCTION = ("Copper", "L1", "Top")


def _arc(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    cx: float,
    cy: float,
    clockwise: bool,
    width: float = 0.2,
) -> object:
    arc_type = getattr(import_module("gerbonara.graphic_primitives"), "Arc")  # noqa: B009
    return arc_type(x1, y1, x2, y2, cx, cy, clockwise, width)


def _distance_to_quarter_arc(x: float, y: float, radius: float) -> float:
    angle = math.atan2(y, x)
    if 0 <= angle <= math.pi / 2:
        return abs(math.hypot(x, y) - radius)
    endpoint = (radius, 0.0) if angle < 0 else (0.0, radius)
    return math.dist((x, y), endpoint)


def _assert_bounds_enclose(
    actual: tuple[float, float, float, float],
    expected: tuple[float, float, float, float],
    maximum_extra: float,
) -> None:
    assert 0 <= expected[0] - actual[0] <= maximum_extra
    assert 0 <= expected[1] - actual[1] <= maximum_extra
    assert 0 <= actual[2] - expected[2] <= maximum_extra
    assert 0 <= actual[3] - expected[3] <= maximum_extra


def test_parsed_quarter_arc_matches_analytic_area_and_round_cap_bounds() -> None:
    layer = read_x2_copper_layer(FIXTURE, FILE_FUNCTION)
    feature = layer.features[0]
    ideal_area = 10 * 0.2 * (math.pi / 2) + math.pi * 0.1**2

    assert layer.source_sha256 == sha256(FIXTURE.read_bytes()).hexdigest()
    assert feature.net == "ARC_NET"
    assert feature.definite_geometry is not None
    assert feature.definite_geometry.area <= ideal_area <= feature.geometry.area
    _assert_bounds_enclose(feature.geometry.bounds, (-0.1, -0.1, 10.1, 10.1), 0.00012)

    for index in range(129):
        angle = math.pi * index / 256
        for radial_offset in (-0.1, 0.1):
            point = Point(
                (10 + radial_offset) * math.cos(angle),
                (10 + radial_offset) * math.sin(angle),
            )
            assert feature.geometry.covers(point)

    for polygon in getattr(feature.definite_geometry, "geoms", (feature.definite_geometry,)):
        for x, y in polygon.exterior.coords:
            assert _distance_to_quarter_arc(x, y, 10) <= 0.1 + 1e-9


def test_clockwise_major_arc_includes_the_expected_three_quadrants() -> None:
    definite, outer, count = arc_primitive_geometries(
        _arc(10, 0, 0, 10, 0, 0, clockwise=True),
        x2_geometry._outer_round_radius,
    )

    assert count > 500
    assert definite.is_valid and outer.is_valid
    _assert_bounds_enclose(outer.bounds, (-10.1, -10.1, 10.1, 10.1), 0.00012)
    assert outer.covers(Point(-10, 0))
    assert outer.covers(Point(0, -10))


def test_full_circle_arc_is_a_closed_annular_trace() -> None:
    definite, outer, count = arc_primitive_geometries(
        _arc(10, 0, 10, 0, 0, 0, clockwise=False),
        x2_geometry._outer_round_radius,
    )
    ideal_area = 2 * math.pi * 10 * 0.2

    assert count > 700
    assert definite.area <= ideal_area <= outer.area
    _assert_bounds_enclose(outer.bounds, (-10.1, -10.1, 10.1, 10.1), 0.00012)


def test_radius_mismatch_and_unbounded_tessellation_fail_closed() -> None:
    with pytest.raises(IncompleteGerberEvidence, match="endpoint radii do not match"):
        arc_primitive_geometries(
            _arc(10, 0, 0, 10.001, 0, 0, clockwise=False),
            x2_geometry._outer_round_radius,
        )

    with pytest.raises(IncompleteGerberEvidence, match="tessellation limit"):
        arc_primitive_geometries(
            _arc(1_000_000, 0, 0, 1_000_000, 0, 0, clockwise=False),
            x2_geometry._outer_round_radius,
        )


def test_layer_arc_segment_budget_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(x2_geometry, "MAX_GERBER_ARC_SEGMENTS", 0)

    with pytest.raises(IncompleteGerberEvidence, match="arc-tessellation budget"):
        read_x2_copper_layer(FIXTURE, FILE_FUNCTION)
