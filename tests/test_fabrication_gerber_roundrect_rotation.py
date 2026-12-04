"""Synthetic bounds, area, and raster checks for rotated RoundRect apertures."""

from __future__ import annotations

import math

import pytest
from PIL import Image, ImageDraw

from kicad_tooling.hwrepo.fabrication_artwork import GerberFeature, GerberLayer
from kicad_tooling.hwrepo.fabrication_connectivity_raster import (
    _Canvas,
    _coordinates,
    _draw_feature,
)
from kicad_tooling.hwrepo.fabrication_paste_area_minimums import (
    _feature_area_mm2,
    _feature_bounds_mm,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


def _rotated_feature(angle: float = 45.0) -> GerberFeature:
    return GerberFeature(
        kind="flash",
        points=((0.0, 0.0),),
        aperture=("RR", (1.6, 1.0, 0.25, angle)),
    )


def test_rotated_roundrect_area_is_independent_of_orientation() -> None:
    feature = _rotated_feature()

    area = _feature_area_mm2(feature)

    assert area == pytest.approx(1.6 * 1.0 - (4 - math.pi) * 0.25**2)


def test_rotated_roundrect_bounds_cover_its_world_axis_aligned_extent() -> None:
    feature = _rotated_feature()
    layer = GerberLayer(name="F.Paste", layer="F.Paste", features=(feature,))
    projected = (1.6 * math.cos(math.pi / 4) + 1.0 * math.sin(math.pi / 4)) / 2

    bounds = _feature_bounds_mm(feature)
    coordinates = _coordinates((layer,), (), ())

    assert bounds == pytest.approx((-projected, -projected, projected, projected))
    assert min(x for x, _ in coordinates) == pytest.approx(-projected)
    assert max(x for x, _ in coordinates) == pytest.approx(projected)
    assert min(y for _, y in coordinates) == pytest.approx(-projected)
    assert max(y for _, y in coordinates) == pytest.approx(projected)


def test_rotated_roundrect_raster_follows_aperture_angle() -> None:
    feature = _rotated_feature()
    layer = GerberLayer(name="F.Cu", layer="F.Cu", features=(feature,))
    coordinates = _coordinates((layer,), (), ())
    xs, ys = zip(*coordinates, strict=True)
    canvas = _Canvas(
        bounds=(min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1),
        density=100,
        width=500,
        height=500,
    )
    image = Image.new("L", (canvas.width, canvas.height), 0)
    _draw_feature(ImageDraw.Draw(image), canvas, feature)

    assert image.getpixel(canvas.point(0.45, 0.45)) == 255
    assert image.getpixel(canvas.point(0.45, -0.45)) == 0
