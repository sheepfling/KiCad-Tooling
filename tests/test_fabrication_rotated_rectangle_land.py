"""Source-to-Gerber matching for bounded rotated rectangular lands."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import GerberFeature, GerberLayer
from kicad_tooling.hwrepo.fabrication_contact_land import (
    missing_source_land_flashes,
    source_land_assessment,
)
from kicad_tooling.hwrepo.fabrication_contact_source import SourceComponentPad

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


def _rect_pad(*, pad_rotation: int, land_rotation: int) -> SourceComponentPad:
    return SourceComponentPad(
        reference="J2",
        number="1",
        net_name="SIGNAL",
        contact_layer="top",
        x_nm=9_000_000,
        y_nm=10_000_000,
        pad_shape="rect",
        size_x_nm=1_600_000,
        size_y_nm=1_000_000,
        pad_rotation_mdeg=pad_rotation,
        land_rotation_mdeg=land_rotation,
        land_orientation_mdeg=land_rotation,
    )


@pytest.mark.parametrize(
    ("pad_rotation", "land_rotation", "dimensions"),
    (
        pytest.param(0, 0, (1.6, 1.0, 0.0), id="unrotated"),
        pytest.param(45_000, 45_000, (1.6, 1.0, 45.0), id="pad-local-diagonal"),
        pytest.param(135_000, 135_000, (1.6, 1.0, 135.0), id="pad-local-135-degree"),
        pytest.param(90_000, 90_000, (1.0, 1.6, 0.0), id="pad-local-quarter-turn"),
        pytest.param(180_000, 180_000, (1.6, 1.0, 0.0), id="pad-local-half-turn"),
        pytest.param(0, 45_000, (1.6, 1.0, 0.0), id="footprint-diagonal"),
        pytest.param(0, 90_000, (1.0, 1.6, 0.0), id="footprint-quarter-turn"),
        pytest.param(45_000, 135_000, (1.6, 1.0, 45.0), id="combined-pad45-footprint90"),
        pytest.param(135_000, 45_000, (1.6, 1.0, 135.0), id="combined-pad135-footprint90"),
    ),
)
def test_supported_rectangular_land_orientations_match_source_flash(
    pad_rotation: int, land_rotation: int, dimensions: tuple[float, float, float]
) -> None:
    assessment = source_land_assessment(
        (_rect_pad(pad_rotation=pad_rotation, land_rotation=land_rotation),), ()
    )
    layer = GerberLayer(
        name="F.Cu",
        layer="F.Cu",
        features=(
            GerberFeature(
                kind="flash",
                points=((9.0, -10.0),),
                aperture=("R", dimensions),
            ),
        ),
    )

    assert assessment.unreviewed == ()
    assert len(assessment.requirements) == 1
    assert assessment.requirements[0].aperture_rotation_mdeg == round(dimensions[2] * 1000)
    assert missing_source_land_flashes((layer,), assessment.requirements) == ()


@pytest.mark.parametrize(
    ("pad_rotation", "land_rotation"),
    (
        pytest.param(150_000, 150_000, id="untested-pad-local-angle"),
        pytest.param(0, 150_000, id="untested-footprint-angle"),
    ),
)
def test_unprobed_rectangular_land_orientations_remain_unreviewed(
    pad_rotation: int, land_rotation: int
) -> None:
    assessment = source_land_assessment(
        (_rect_pad(pad_rotation=pad_rotation, land_rotation=land_rotation),), ()
    )

    assert assessment.requirements == ()
    assert len(assessment.unreviewed) == 1
    assert assessment.unreviewed[0].reason == "unsupported_rotation"


@pytest.mark.parametrize(
    "dimensions",
    (
        pytest.param((1.5, 1.0, 45.0), id="wrong-width"),
        pytest.param((1.6, 1.0, 30.0), id="wrong-angle"),
    ),
)
def test_mismatched_rotated_rectangle_is_not_a_source_land_match(
    dimensions: tuple[float, float, float],
) -> None:
    assessment = source_land_assessment((_rect_pad(pad_rotation=45_000, land_rotation=45_000),), ())
    layer = GerberLayer(
        name="F.Cu",
        layer="F.Cu",
        features=(
            GerberFeature(
                kind="flash",
                points=((9.0, -10.0),),
                aperture=("R", dimensions),
            ),
        ),
    )

    missing = missing_source_land_flashes((layer,), assessment.requirements)

    assert len(missing) == 1
    assert missing[0].requirement.contact == "J2-1"
    assert missing[0].layers == ("F.Cu",)
