"""Check the bounded KiCad variable-vertex Outline aperture parser."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import (
    UnsupportedFabricationFormat,
    parse_gerber,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURE = Path(__file__).parent / "fixtures/fabrication-connectivity/outline-8p-aperture.gbr"
_OUTLINES = (
    (5, "0.0X1.0X1.0X0.3X0.6X-0.8X-0.6X-0.8X-1.0X0.3"),
    (6, "1.0X0.0X0.5X0.866X-0.5X0.866X-1.0X0.0X-0.5X-0.866X0.5X-0.866"),
    (7, "0.0X1.0X0.8X0.7X1.0X0.0X0.6X-0.8X-0.6X-0.8X-1.0X0.0X-0.8X0.7"),
    (
        8,
        (
            "-0.800000X0.250000X-0.550000X0.500000X0.550000X0.500000X"
            "0.800000X0.250000X0.800000X-0.250000X0.550000X-0.500000X"
            "-0.550000X-0.500000X-0.800000X-0.250000"
        ),
    ),
)


def test_native_outline8p_fixture_parses_as_a_closed_local_polygon() -> None:
    feature = parse_gerber(_FIXTURE, "F.Cu").features[0]

    assert feature.kind == "flash"
    assert feature.points == ((13.0, -10.0),)
    assert feature.aperture is not None
    assert feature.aperture[0] == "FP"
    assert feature.aperture[1] == (
        -0.8,
        0.25,
        -0.55,
        0.5,
        0.55,
        0.5,
        0.8,
        0.25,
        0.8,
        -0.25,
        0.55,
        -0.5,
        -0.55,
        -0.5,
        -0.8,
        -0.25,
        -0.8,
        0.25,
    )


@pytest.mark.parametrize(("vertex_count", "coordinates"), _OUTLINES)
def test_native_outline_templates_support_five_through_eight_vertices(
    tmp_path: Path, vertex_count: int, coordinates: str
) -> None:
    source = _FIXTURE.read_text(encoding="utf-8")
    aperture_line = next(line for line in source.splitlines() if line.startswith("%ADD10"))
    replacement = f"%ADD10Outline{vertex_count}P,{coordinates}X0.000000*%"
    source = source.replace(aperture_line, replacement, 1)
    gerber = tmp_path / f"outline{vertex_count}p.gbr"
    gerber.write_text(source, encoding="utf-8")

    feature = parse_gerber(gerber, "F.Cu").features[0]

    assert feature.aperture is not None
    assert feature.aperture[0] == "FP"
    assert len(feature.aperture[1]) == 2 * (vertex_count + 1)


@pytest.mark.parametrize(
    ("source_change", "replacement", "message"),
    (
        ("4,1,8,$1,", "4,1,7,$1,", "macro definition"),
        ("X-0.250000X0.000000*%", "X-0.250000X360.000000*%", "rotation"),
        ("X-0.250000X0.000000*%", "X-0.250000*%", "aperture parameters"),
        ("%AMOutline8P*", "%AMUnsupportedP*", "macro"),
    ),
)
def test_outline8p_variants_outside_the_bounded_signature_fail_closed(
    tmp_path: Path, source_change: str, replacement: str, message: str
) -> None:
    source = _FIXTURE.read_text(encoding="utf-8")
    assert source.count(source_change) == 1
    gerber = tmp_path / "outline8p.gbr"
    gerber.write_text(source.replace(source_change, replacement, 1), encoding="utf-8")

    with pytest.raises(UnsupportedFabricationFormat, match=message):
        parse_gerber(gerber, "F.Cu")


def test_outline8p_self_intersection_is_rejected(tmp_path: Path) -> None:
    source = _FIXTURE.read_text(encoding="utf-8")
    old = "-0.800000X0.250000X-0.550000X0.500000X0.550000X0.500000"
    new = "0.0X0.0X2.0X2.0X0.0X2.0"
    assert source.count(old) == 1
    source = source.replace(old, new, 1)
    remainder = "X0.800000X0.250000X0.800000X-0.250000X0.550000X-0.500000X"
    replacement = "X2.0X0.0X3.0X0.0X3.0X3.0X"
    assert source.count(remainder) == 1
    source = source.replace(remainder, replacement, 1)
    tail = "-0.550000X-0.500000X-0.800000X-0.250000X0.000000*%"
    assert source.count(tail) == 1
    source = source.replace(tail, "-1.0X3.0X-1.0X1.0X0.000000*%", 1)
    gerber = tmp_path / "outline8p-self-intersection.gbr"
    gerber.write_text(source, encoding="utf-8")

    with pytest.raises(UnsupportedFabricationFormat, match="self-intersects"):
        parse_gerber(gerber, "F.Cu")
