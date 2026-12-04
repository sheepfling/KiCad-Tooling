"""Bounded parsing and geometry checks for KiCad's diagonal oval aperture."""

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

_MACRO = """%AMHorizOval*
0 Thick line with rounded ends*
0 $1 width*
0 $2 $3 position (X,Y) of the first rounded end*
0 $4 $5 position (X,Y) of the second rounded end*
0 Add line between two ends*
20,1,$1,$2,$3,$4,$5,0*
0 Add two circle primitives to create the rounded ends*
1,1,$1,$2,$3*
1,1,$1,$4,$5*%"""


def _gerber(
    tmp_path: Path,
    *,
    units: str = "MOMM",
    parameters: str = "1.0X0.212132X0.212132X-0.212132X-0.212132X0",
) -> Path:
    path = tmp_path / "diagonal-oval.gbr"
    path.write_text(
        f"%FSLAX46Y46*%\n%{units}*%\n{_MACRO}\n%ADD10HorizOval,{parameters}*%\n"
        "D10*\nX0Y0D03*\nM02*\n",
        encoding="utf-8",
    )
    return path


def test_kicad_horizoval_macro_exports_capsule_dimensions_and_angle(tmp_path: Path) -> None:
    feature = parse_gerber(_gerber(tmp_path), "F.Cu").features[0]

    assert feature.kind == "flash"
    assert feature.aperture is not None
    assert feature.aperture[0] == "O"
    assert feature.aperture[1] == pytest.approx((1.6, 1.0, 45.0), abs=1e-5)


def test_kicad_horizoval_scales_dimensions_but_not_angle_from_inches(tmp_path: Path) -> None:
    feature = parse_gerber(
        _gerber(
            tmp_path,
            units="MOIN",
            parameters="0.0393701X0.008351X0.008351X-0.008351X-0.008351X0",
        ),
        "F.Cu",
    ).features[0]

    assert feature.aperture is not None
    assert feature.aperture[0] == "O"
    assert feature.aperture[1][0] == pytest.approx(1.6, abs=0.0001)
    assert feature.aperture[1][1] == pytest.approx(1.0, abs=0.0001)
    assert feature.aperture[1][2] == pytest.approx(45.0, abs=0.001)


@pytest.mark.parametrize(
    ("macro", "parameters"),
    (
        pytest.param(
            _MACRO.replace("20,1,$1,$2,$3,$4,$5,0", "20,1,$1,$2,$3,$4,$5,45"),
            "1X.2X.2X-.2X-.2X0",
            id="altered-macro-primitive",
        ),
        pytest.param(_MACRO, "1X.2X.2X.2X.2X0", id="off-center-endpoints"),
        pytest.param(_MACRO, "1X.2X.2X.2X-.2X0", id="zero-separation"),
        pytest.param(_MACRO, "1X.2X.2X-.2X-.2X45", id="reserved-angle"),
        pytest.param(_MACRO, "1X.2X.2X-.2X-.2Xnan", id="non-finite"),
    ),
)
def test_unbounded_horizoval_forms_remain_unsupported(
    tmp_path: Path, macro: str, parameters: str
) -> None:
    path = tmp_path / "invalid.gbr"
    path.write_text(
        f"%FSLAX46Y46*%\n%MOMM*%\n{macro}\n%ADD10HorizOval,{parameters}*%\nD10*\nX0Y0D03*\nM02*\n",
        encoding="utf-8",
    )

    with pytest.raises(UnsupportedFabricationFormat, match="HorizOval"):
        parse_gerber(path, "F.Cu")


def test_rotated_oval_area_bounds_and_raster_share_capsule_geometry() -> None:
    feature = GerberFeature(kind="flash", points=((0.0, 0.0),), aperture=("O", (1.6, 1.0, 45.0)))
    layer = GerberLayer(name="F.Cu", layer="F.Cu", features=(feature,))
    extent = 0.3 * math.cos(math.pi / 4) + 0.5
    coordinates = _coordinates((layer,), (), ())
    canvas = _Canvas(
        bounds=(-extent - 1, -extent - 1, extent + 1, extent + 1),
        density=100,
        width=500,
        height=500,
    )
    image = Image.new("L", (canvas.width, canvas.height), 0)
    _draw_feature(ImageDraw.Draw(image), canvas, feature)

    assert _feature_area_mm2(feature) == pytest.approx(0.6 + math.pi / 4)
    assert _feature_bounds_mm(feature) == pytest.approx((-extent, -extent, extent, extent))
    assert min(x for x, _ in coordinates) == pytest.approx(-extent)
    assert max(x for x, _ in coordinates) == pytest.approx(extent)
    assert image.getpixel(canvas.point(0.4, 0.4)) == 255
    assert image.getpixel(canvas.point(0.4, -0.4)) == 0
