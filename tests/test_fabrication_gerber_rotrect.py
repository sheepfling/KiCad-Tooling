"""Bounded parsing, matching, and raster geometry for rotated rectangles."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from kicad_tooling.hwrepo.fabrication_artwork import (
    GerberFeature,
    GerberLayer,
    UnsupportedFabricationFormat,
    parse_gerber,
)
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

_MACRO = """%AMRotRect*
0 Rectangle, with rotation*
0 The origin of the aperture is its center*
0 $1 length*
0 $2 width*
0 $3 Rotation angle, in degrees counterclockwise*
0 Add horizontal line*
21,1,$1,$2,0,0,$3*%"""


def _gerber(tmp_path: Path, *, units: str = "MOMM", parameters: str = "1.6X1.0X45") -> Path:
    path = tmp_path / "rotated-rectangle.gbr"
    path.write_text(
        f"%FSLAX46Y46*%\n%{units}*%\n{_MACRO}\n%ADD10RotRect,{parameters}*%\n"
        "D10*\nX0Y0D03*\nM02*\n",
        encoding="utf-8",
    )
    return path


def test_kicad_rotrect_macro_exports_rotated_rectangle_geometry(tmp_path: Path) -> None:
    feature = parse_gerber(_gerber(tmp_path), "F.Cu").features[0]

    assert feature.kind == "flash"
    assert feature.aperture == ("R", (1.6, 1.0, 45.0))


def test_kicad_rotrect_converts_dimensions_but_not_angle_from_inches(tmp_path: Path) -> None:
    feature = parse_gerber(
        _gerber(tmp_path, units="MOIN", parameters="0.06X0.03X-45"), "F.Cu"
    ).features[0]

    assert feature.aperture is not None
    assert feature.aperture[0] == "R"
    assert feature.aperture[1] == pytest.approx((1.524, 0.762, 135.0))


@pytest.mark.parametrize(
    ("macro", "parameters"),
    (
        pytest.param(
            _MACRO.replace("21,1,$1,$2,0,0,$3", "21,1,$1,$2,0,0,0"),
            "1.6X1X45",
            id="unrotated-primitive",
        ),
        pytest.param(_MACRO, "0X1X45", id="zero-width"),
        pytest.param(_MACRO, "1X-1X45", id="negative-height"),
        pytest.param(_MACRO, "1X1Xnan", id="non-finite-angle"),
        pytest.param(_MACRO, "1X1", id="missing-angle"),
    ),
)
def test_unbounded_rotrect_forms_remain_unsupported(
    tmp_path: Path, macro: str, parameters: str
) -> None:
    path = tmp_path / "invalid.gbr"
    path.write_text(
        f"%FSLAX46Y46*%\n%MOMM*%\n{macro}\n%ADD10RotRect,{parameters}*%\nD10*\nX0Y0D03*\nM02*\n",
        encoding="utf-8",
    )

    with pytest.raises(UnsupportedFabricationFormat, match="RotRect|rectangle"):
        parse_gerber(path, "F.Cu")


def test_rotated_rectangle_geometry_is_shared_by_area_bounds_and_raster() -> None:
    feature = GerberFeature(kind="flash", points=((0.0, 0.0),), aperture=("R", (1.6, 1.0, 45.0)))
    layer = GerberLayer(name="F.Cu", layer="F.Cu", features=(feature,))
    extent = (1.6 * math.cos(math.pi / 4) + 1.0 * math.sin(math.pi / 4)) / 2
    coordinates = _coordinates((layer,), (), ())
    canvas = _Canvas(
        bounds=(-extent - 1, -extent - 1, extent + 1, extent + 1),
        density=100,
        width=500,
        height=500,
    )
    image = Image.new("L", (canvas.width, canvas.height), 0)
    _draw_feature(ImageDraw.Draw(image), canvas, feature)

    assert _feature_area_mm2(feature) == pytest.approx(1.6)
    assert _feature_bounds_mm(feature) == pytest.approx((-extent, -extent, extent, extent))
    assert min(x for x, _ in coordinates) == pytest.approx(-extent)
    assert max(x for x, _ in coordinates) == pytest.approx(extent)
    assert image.getpixel(canvas.point(0.4, 0.4)) == 255
    assert image.getpixel(canvas.point(0.4, -0.4)) == 0
