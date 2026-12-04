"""Check supported rotations for KiCad's bounded polygon aperture macros."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import parse_gerber

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FREEPOLY = """%FSLAX46Y46*%
%MOMM*%
%AMFreePoly0*4,1,5,-0.5,-0.5,0.5,-0.5,0.5,0.5,-0.5,0.5,-0.5,-0.5,$1*%
%ADD10FreePoly0,45.000000*%
D10*
X1000000Y-2000000D03*
M02*
"""


def test_freepoly_aperture_rotation_transforms_closed_vertices(tmp_path: Path) -> None:
    gerber = tmp_path / "rotated-freepoly.gbr"
    gerber.write_text(_FREEPOLY, encoding="utf-8")

    feature = parse_gerber(gerber, "F.Cu").features[0]

    assert feature.aperture is not None
    shape, coordinates = feature.aperture
    points = tuple(zip(coordinates[::2], coordinates[1::2], strict=True))
    assert shape == "FP"
    assert points[0] == pytest.approx((0.0, -(2**0.5) / 2))
    assert points[0] == pytest.approx(points[-1])


def test_outline_aperture_rotation_transforms_closed_vertices(tmp_path: Path) -> None:
    fixture = Path(__file__).parent / "fixtures/fabrication-connectivity/outline-8p-aperture.gbr"
    source = fixture.read_text(encoding="utf-8")
    aperture_line = next(line for line in source.splitlines() if line.startswith("%ADD10Outline8P"))
    assert aperture_line.endswith("X0.000000*%")
    source = source.replace(
        aperture_line, aperture_line.replace("X0.000000*%", "X45.000000*%", 1), 1
    )
    gerber = tmp_path / "rotated-outline8p.gbr"
    gerber.write_text(source, encoding="utf-8")

    feature = parse_gerber(gerber, "F.Cu").features[0]

    assert feature.aperture is not None
    shape, coordinates = feature.aperture
    points = tuple(zip(coordinates[::2], coordinates[1::2], strict=True))
    assert shape == "FP"
    assert points[0] == pytest.approx((-0.742462, -0.388909), abs=1e-6)
    assert points[0] == pytest.approx(points[-1])
