"""Validate standard Gerber aperture parameters and raster bounds."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import (
    UnsupportedFabricationFormat,
    parse_gerber,
)
from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import FabricationConnectivitySettings
from kicad_tooling.hwrepo.fabrication_connectivity_raster import _canvas
from tests.fabrication_connectivity_support import write_synthetic_fabrication

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.fabrication_lint,
    pytest.mark.pcb_lint,
]

_CIRCULAR_APERTURE = "%ADD10C,0.500000*%"


def _rewrite_aperture(tmp_path: Path, value: str) -> tuple[Path, Path, Path]:
    board, fabrication = write_synthetic_fabrication(tmp_path)
    gerber = fabrication / "board-F_Cu.gbr"
    source = gerber.read_text(encoding="utf-8")
    assert source.count(_CIRCULAR_APERTURE) == 1
    gerber.write_text(
        source.replace(_CIRCULAR_APERTURE, f"%ADD10C,{value}*%", 1),
        encoding="utf-8",
    )
    return board, fabrication, gerber


def _write_aperture_definition(tmp_path: Path, kind: str, parameters: str) -> Path:
    gerber = tmp_path / "aperture.gbr"
    gerber.write_text(
        "\n".join(
            (
                "%FSLAX26Y26*%",
                "%MOMM*%",
                f"%ADD10{kind},{parameters}*%",
                "D10*",
                "X0Y0D03*",
                "M02*",
                "",
            )
        ),
        encoding="utf-8",
    )
    return gerber


def _add_unused_aperture(tmp_path: Path, kind: str, parameters: str) -> tuple[Path, Path, Path]:
    board, fabrication = write_synthetic_fabrication(tmp_path)
    gerber = fabrication / "board-F_Cu.gbr"
    source = gerber.read_text(encoding="utf-8")
    assert source.count(_CIRCULAR_APERTURE) == 1
    gerber.write_text(
        source.replace(
            _CIRCULAR_APERTURE,
            f"{_CIRCULAR_APERTURE}\n%ADD12{kind},{parameters}*%",
            1,
        ),
        encoding="utf-8",
    )
    return board, fabrication, gerber


def _write_kicad_roundrect_gerber(
    tmp_path: Path, *, altered: bool = False, parameters: str | None = None
) -> Path:
    macro = """%AMRoundRect*
0 Rectangle with rounded corners*
0 $1 Rounding radius*
0 $2 $3 $4 $5 $6 $7 $8 $9 X,Y pos of 4 corners*
0 Add a 4 corners polygon primitive as box body*
4,1,4,$2,$3,$4,$5,$6,$7,$8,$9,$2,$3,0*
0 Add four circle primitives for the rounded corners*
1,1,$1+$1,$2,$3*
1,1,$1+$1,$4,$5*
1,1,$1+$1,$6,$7*
1,1,$1+$1,$8,$9*
0 Add four rect primitives between the rounded corners*
20,1,$1+$1,$2,$3,$4,$5,0*
20,1,$1+$1,$4,$5,$6,$7,0*
20,1,$1+$1,$6,$7,$8,$9,0*
20,1,$1+$1,$8,$9,$2,$3,0*%"""
    if altered:
        macro = macro.replace("1,1,$1+$1,$2,$3*", "1,1,$1,$2,$3*", 1)
    gerber = tmp_path / "roundrect.gbr"
    aperture_parameters = parameters or (
        "0.200000X-0.400000X-0.200000X0.400000X-0.200000X0.400000X0.200000X-0.400000X0.200000X0"
    )
    gerber.write_text(
        f"""%FSLAX46Y46*%
%MOMM*%
{macro}
%ADD10RoundRect,{aperture_parameters}*%
D10*
X0Y0D03*
M02*
""",
        encoding="utf-8",
    )
    return gerber


@pytest.mark.parametrize(
    "value",
    (
        pytest.param("nan", id="nan"),
        pytest.param("inf", id="infinity"),
        pytest.param("-inf", id="negative-infinity"),
        pytest.param("1e309", id="decimal-overflows-double"),
        pytest.param("9" * 309, id="large-decimal-overflows-double"),
        pytest.param("0.5X", id="empty-trailing-dimension"),
        pytest.param("٠.٥", id="non-ascii-decimal-digits"),
    ),
)
def test_non_finite_aperture_values_are_unsupported(tmp_path: Path, value: str) -> None:
    _, _, gerber = _rewrite_aperture(tmp_path, value)

    with pytest.raises(UnsupportedFabricationFormat, match="aperture.*finite"):
        parse_gerber(gerber, "F.Cu")


def test_non_finite_aperture_blocks_source_bound_analysis(tmp_path: Path) -> None:
    board, fabrication, _ = _rewrite_aperture(tmp_path, "inf")

    result = analyze_fabrication_connectivity(
        board,
        fabrication,
        FabricationConnectivitySettings(),
    )

    assert result.analyzer_version == "72"
    assert result.status == "UNSUPPORTED"
    assert "aperture" in result.unsupported_reasons[0]
    assert result.findings == ()


@pytest.mark.parametrize("value", ("0.500000", ".5", "+0.5"))
def test_finite_gerber_decimal_aperture_values_remain_supported(
    tmp_path: Path,
    value: str,
) -> None:
    _, _, gerber = _rewrite_aperture(tmp_path, value)

    layer = parse_gerber(gerber, "F.Cu")

    assert layer.features


def test_kicad_roundrect_macro_exports_source_dimensions_and_radius(tmp_path: Path) -> None:
    gerber = _write_kicad_roundrect_gerber(tmp_path)

    layer = parse_gerber(gerber, "F.Paste")

    assert layer.features[0].aperture is not None
    shape, dimensions = layer.features[0].aperture
    assert shape == "RR"
    assert dimensions == pytest.approx((1.2, 0.8, 0.2))


@pytest.mark.parametrize(
    ("parameters", "expected"),
    (
        pytest.param(
            "0.200000X-0.141421X-0.424264X0.424264X0.141421X"
            "0.141421X0.424264X-0.424264X-0.141421X0",
            (1.2, 0.8, 0.2, 45.0),
            id="rotated-45-degrees",
        ),
        pytest.param(
            "0.200000X0.200000X-0.400000X0.200000X0.400000X"
            "-0.200000X0.400000X-0.200000X-0.400000X0",
            (0.8, 1.2, 0.2),
            id="quarter-turn-normalizes-world-dimensions",
        ),
        pytest.param(
            "0.200000X0.400000X0.200000X-0.400000X0.200000X"
            "-0.400000X-0.200000X0.400000X-0.200000X0",
            (1.2, 0.8, 0.2),
            id="half-turn-symmetric",
        ),
    ),
)
def test_kicad_roundrect_macro_recovers_rotated_rectangle_geometry(
    tmp_path: Path,
    parameters: str,
    expected: tuple[float, ...],
) -> None:
    gerber = _write_kicad_roundrect_gerber(tmp_path, parameters=parameters)

    feature = parse_gerber(gerber, "F.Paste").features[0]

    assert feature.aperture is not None
    assert feature.aperture[0] == "RR"
    assert feature.aperture[1] == pytest.approx(expected, abs=1e-6)


@pytest.mark.parametrize(
    "parameters",
    (
        pytest.param(
            "0.200000X-0.300000X-0.200000X0.500000X-0.200000X"
            "0.500000X0.200000X-0.300000X0.200000X0",
            id="off-center-corner-rectangle",
        ),
        pytest.param(
            "0.200000X-0.400000X-0.200000X0.400000X-0.200000X"
            "0.500000X0.200000X-0.400000X0.200000X0",
            id="non-rectangular-corner-centers",
        ),
    ),
)
def test_kicad_roundrect_macro_rejects_off_center_or_skewed_coordinates(
    tmp_path: Path, parameters: str
) -> None:
    gerber = _write_kicad_roundrect_gerber(tmp_path, parameters=parameters)

    with pytest.raises(UnsupportedFabricationFormat, match="corner coordinates"):
        parse_gerber(gerber, "F.Paste")


def test_kicad_roundrect_macro_rejects_nonzero_aperture_rotation(tmp_path: Path) -> None:
    gerber = _write_kicad_roundrect_gerber(
        tmp_path,
        parameters=(
            "0.200000X-0.400000X-0.200000X0.400000X-0.200000X"
            "0.400000X0.200000X-0.400000X0.200000X15.000000"
        ),
    )

    with pytest.raises(UnsupportedFabricationFormat, match="radius or rotation"):
        parse_gerber(gerber, "F.Paste")


def test_kicad_freepoly_macro_exports_closed_local_outline(tmp_path: Path) -> None:
    gerber = tmp_path / "freepoly.gbr"
    gerber.write_text(
        """%FSLAX46Y46*%
%MOMM*%
%AMFreePoly0*4,1,5,-0.5,-0.5,0.5,-0.5,0.5,0.5,-0.5,0.5,-0.5,-0.5,$1*%
%ADD10FreePoly0,0.000000*%
D10*
X1000000Y-2000000D03*
M02*
""",
        encoding="utf-8",
    )

    feature = parse_gerber(gerber, "F.Cu").features[0]

    assert feature.kind == "flash"
    assert feature.points == ((1.0, -2.0),)
    assert feature.aperture == ("FP", (-0.5, -0.5, 0.5, -0.5, 0.5, 0.5, -0.5, 0.5, -0.5, -0.5))


@pytest.mark.parametrize(
    ("source_change", "replacement", "message"),
    (
        ("4,1,5,", "4,1,6,", "contour"),
        ("%ADD10FreePoly0,0.000000*%", "%ADD10FreePoly0,360.000000*%", "rotation"),
    ),
)
def test_unsupported_freepoly_geometry_fails_closed(
    tmp_path: Path, source_change: str, replacement: str, message: str
) -> None:
    source = """%FSLAX46Y46*%
%MOMM*%
%AMFreePoly0*4,1,5,-0.5,-0.5,0.5,-0.5,0.5,0.5,-0.5,0.5,-0.5,-0.5,$1*%
%ADD10FreePoly0,0.000000*%
D10*
X1000000Y-2000000D03*
M02*
"""
    gerber = tmp_path / "unsupported-freepoly.gbr"
    source = source.replace(source_change, replacement, 1)
    gerber.write_text(source, encoding="utf-8")

    with pytest.raises(UnsupportedFabricationFormat, match=message):
        parse_gerber(gerber, "F.Cu")


def test_unknown_kicad_roundrect_macro_primitive_is_rejected(tmp_path: Path) -> None:
    gerber = _write_kicad_roundrect_gerber(tmp_path, altered=True)

    with pytest.raises(UnsupportedFabricationFormat, match="RoundRect macro definition"):
        parse_gerber(gerber, "F.Paste")


@pytest.mark.parametrize(
    ("kind", "parameters"),
    (
        pytest.param("R", "0.5", id="rectangle-missing-y-size"),
        pytest.param("O", "0.5", id="obround-missing-y-size"),
        pytest.param("R", "0X0.5", id="rectangle-zero-x-size"),
        pytest.param("R", "0.5X-0.25", id="rectangle-negative-y-size"),
        pytest.param("O", "0.5X0", id="obround-zero-y-size"),
        pytest.param("O", "-0.5X0.25", id="obround-negative-x-size"),
        pytest.param("P", "0X3", id="polygon-zero-diameter"),
        pytest.param("P", "-0.5X3", id="polygon-negative-diameter"),
        pytest.param("P", "0.5X2", id="polygon-too-few-vertices"),
        pytest.param("P", "0.5X13", id="polygon-too-many-vertices"),
        pytest.param("P", "0.5X2.5", id="polygon-fractional-vertices"),
        pytest.param("P", "0.5X3.0", id="polygon-decimal-vertex-token"),
        pytest.param("P", "0.5X1000000000", id="polygon-unbounded-vertices"),
    ),
)
def test_invalid_standard_aperture_parameters_are_unsupported(
    tmp_path: Path, kind: str, parameters: str
) -> None:
    gerber = _write_aperture_definition(tmp_path, kind, parameters)

    with pytest.raises(UnsupportedFabricationFormat, match="aperture"):
        parse_gerber(gerber, "F.Cu")


@pytest.mark.parametrize(
    ("kind", "parameters", "expected"),
    (
        pytest.param("C", "0", ("C", (0.0,)), id="zero-diameter-circle-is-valid"),
        pytest.param("R", "0.25X0.5", ("R", (0.25, 0.5)), id="rectangle"),
        pytest.param("O", "0.25X0.5", ("O", (0.25, 0.5)), id="obround"),
        pytest.param("P", "0.5X3", ("P", (0.5, 3.0)), id="triangle"),
        pytest.param(
            "P",
            "0.5X12X-30.25",
            ("P", (0.5, 12.0, -30.25)),
            id="rotated-twelve-vertex-polygon",
        ),
    ),
)
def test_supported_standard_aperture_boundaries_remain_valid(
    tmp_path: Path,
    kind: str,
    parameters: str,
    expected: tuple[str, tuple[float, ...]],
) -> None:
    gerber = _write_aperture_definition(tmp_path, kind, parameters)

    layer = parse_gerber(gerber, "F.Cu")

    assert len(layer.features) == 1
    assert layer.features[0].aperture == expected


def test_polygon_vertex_count_does_not_expand_its_physical_bounds(tmp_path: Path) -> None:
    gerber = _write_aperture_definition(tmp_path, "P", "0.5X12")
    layer = parse_gerber(gerber, "F.Cu")

    canvas = _canvas((layer,), (), (), density=10)

    assert canvas.bounds == (-1.25, -1.25, 1.25, 1.25)


def test_invalid_polygon_parameters_block_source_bound_analysis(tmp_path: Path) -> None:
    board, fabrication, _ = _add_unused_aperture(tmp_path, "P", "0.5X2.5")

    result = analyze_fabrication_connectivity(
        board,
        fabrication,
        FabricationConnectivitySettings(),
    )

    assert result.analyzer_version == "72"
    assert result.status == "UNSUPPORTED"
    assert "aperture" in result.unsupported_reasons[0]
    assert result.findings == ()
