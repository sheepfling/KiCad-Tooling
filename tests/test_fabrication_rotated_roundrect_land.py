"""Source-land matching for native rotated RoundRect flashes."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import GerberFeature, GerberLayer
from kicad_tooling.hwrepo.fabrication_contact_land import (
    missing_source_land_flashes,
    source_land_assessment,
)
from kicad_tooling.hwrepo.fabrication_contact_source import SourceComponentPad

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


def _roundrect_pad(
    *, pad_rotation: int, land_rotation: int, land_orientation: int | None = None
) -> SourceComponentPad:
    return SourceComponentPad(
        reference="J2",
        number="1",
        net_name="SIGNAL",
        contact_layer="top",
        x_nm=9_000_000,
        y_nm=10_000_000,
        pad_shape="roundrect",
        size_x_nm=1_600_000,
        size_y_nm=1_000_000,
        roundrect_rratio=0.25,
        pad_rotation_mdeg=pad_rotation,
        land_rotation_mdeg=land_rotation,
        land_orientation_mdeg=(land_rotation if land_orientation is None else land_orientation),
    )


@pytest.mark.parametrize(
    (
        "pad_rotation",
        "land_rotation",
        "land_orientation",
        "aperture",
        "expected_rotation",
    ),
    (
        pytest.param(45_000, 45_000, 45_000, (1.6, 1.0, 0.25, 45.0), 45_000, id="pad-local-45"),
        pytest.param(
            135_000,
            135_000,
            135_000,
            (1.6, 1.0, 0.25, 135.0),
            135_000,
            id="pad-local-135-no-footprint",
        ),
        pytest.param(
            225_000,
            225_000,
            225_000,
            (1.6, 1.0, 0.25, 45.0),
            45_000,
            id="pad-local-225-no-footprint",
        ),
        pytest.param(
            315_000,
            135_000,
            315_000,
            (1.6, 1.0, 0.25, 135.0),
            135_000,
            id="pad-local-315-no-footprint",
        ),
        pytest.param(90_000, 90_000, 90_000, (1.0, 1.6, 0.25), 0, id="pad-local-90"),
        pytest.param(270_000, 90_000, 270_000, (1.0, 1.6, 0.25), 0, id="pad-local-270"),
        pytest.param(180_000, 0, 180_000, (1.6, 1.0, 0.25), 0, id="pad-local-180"),
        pytest.param(0, 45_000, 45_000, (1.6, 1.0, 0.25), 0, id="footprint-only-45"),
        pytest.param(0, 90_000, 90_000, (1.6, 1.0, 0.25), 0, id="footprint-only-90"),
        pytest.param(0, 0, 180_000, (1.6, 1.0, 0.25), 0, id="footprint-only-180"),
        pytest.param(0, 0, 0, (1.6, 1.0, 0.25), 0, id="unrotated"),
    ),
)
def test_supported_native_roundrect_rotations_match_source_flash(
    pad_rotation: int,
    land_rotation: int,
    land_orientation: int,
    aperture: tuple[float, ...],
    expected_rotation: int,
) -> None:
    assessment = source_land_assessment(
        (
            _roundrect_pad(
                pad_rotation=pad_rotation,
                land_rotation=land_rotation,
                land_orientation=land_orientation,
            ),
        ),
        (),
    )
    layer = GerberLayer(
        name="F.Cu",
        layer="F.Cu",
        features=(
            GerberFeature(
                kind="flash",
                points=((9.0, -10.0),),
                aperture=("RR", aperture),
            ),
        ),
    )

    assert assessment.unreviewed == ()
    assert len(assessment.requirements) == 1
    assert assessment.requirements[0].aperture_rotation_mdeg == expected_rotation
    assert missing_source_land_flashes((layer,), assessment.requirements) == ()


@pytest.mark.parametrize(
    ("pad_rotation", "footprint_rotation", "aperture", "expected_rotation"),
    (
        pytest.param(45_000, 45_000, (1.6, 1.0, 0.25, 45.0), 45_000, id="pad-45-footprint-45"),
        pytest.param(45_000, 90_000, (1.6, 1.0, 0.25, 45.0), 45_000, id="pad-45-footprint-90"),
        pytest.param(45_000, 135_000, (1.6, 1.0, 0.25, 45.0), 45_000, id="pad-45-footprint-135"),
        pytest.param(135_000, 0, (1.6, 1.0, 0.25, 135.0), 135_000, id="pad-135-no-footprint"),
        pytest.param(135_000, 45_000, (1.6, 1.0, 0.25, 135.0), 135_000, id="pad-135-footprint-45"),
        pytest.param(135_000, 90_000, (1.6, 1.0, 0.25, 135.0), 135_000, id="pad-135-footprint-90"),
        pytest.param(
            135_000, 135_000, (1.6, 1.0, 0.25, 135.0), 135_000, id="pad-135-footprint-135"
        ),
        pytest.param(225_000, 0, (1.6, 1.0, 0.25, 45.0), 45_000, id="pad-225-footprint-0"),
        pytest.param(225_000, 45_000, (1.6, 1.0, 0.25, 45.0), 45_000, id="pad-225-footprint-45"),
        pytest.param(225_000, 90_000, (1.6, 1.0, 0.25, 45.0), 45_000, id="pad-225-footprint-90"),
        pytest.param(225_000, 135_000, (1.6, 1.0, 0.25, 45.0), 45_000, id="pad-225-footprint-135"),
        pytest.param(270_000, 45_000, (1.0, 1.6, 0.25), 0, id="pad-270-footprint-45"),
        pytest.param(270_000, 90_000, (1.0, 1.6, 0.25), 0, id="pad-270-footprint-90"),
        pytest.param(270_000, 135_000, (1.0, 1.6, 0.25), 0, id="pad-270-footprint-135"),
        pytest.param(270_000, 17_500, (1.0, 1.6, 0.25), 0, id="pad-270-footprint-17_5"),
        pytest.param(270_000, 30_000, (1.0, 1.6, 0.25), 0, id="pad-270-footprint-30"),
        pytest.param(270_000, 180_000, (1.0, 1.6, 0.25), 0, id="pad-270-footprint-180"),
        pytest.param(270_000, 225_000, (1.0, 1.6, 0.25), 0, id="pad-270-footprint-225"),
        pytest.param(270_000, 270_000, (1.0, 1.6, 0.25), 0, id="pad-270-footprint-270"),
        pytest.param(270_000, 315_000, (1.0, 1.6, 0.25), 0, id="pad-270-footprint-315"),
        pytest.param(315_000, 0, (1.6, 1.0, 0.25, 135.0), 135_000, id="pad-315-no-footprint"),
        pytest.param(315_000, 45_000, (1.6, 1.0, 0.25, 135.0), 135_000, id="pad-315-footprint-45"),
        pytest.param(315_000, 90_000, (1.6, 1.0, 0.25, 135.0), 135_000, id="pad-315-footprint-90"),
        pytest.param(
            315_000, 135_000, (1.6, 1.0, 0.25, 135.0), 135_000, id="pad-315-footprint-135"
        ),
    ),
)
def test_native_combined_roundrect_rotation_matches_pad_local_aperture(
    pad_rotation: int,
    footprint_rotation: int,
    aperture: tuple[float, ...],
    expected_rotation: int,
) -> None:
    land_orientation = (pad_rotation + footprint_rotation) % 360_000
    pad = _roundrect_pad(
        pad_rotation=pad_rotation,
        land_rotation=land_orientation % 180_000,
        land_orientation=land_orientation,
    )
    assessment = source_land_assessment((pad,), ())
    layer = GerberLayer(
        name="F.Cu",
        layer="F.Cu",
        features=(
            GerberFeature(
                kind="flash",
                points=((9.0, -10.0),),
                aperture=("RR", aperture),
            ),
        ),
    )

    assert assessment.unreviewed == ()
    assert len(assessment.requirements) == 1
    assert assessment.requirements[0].aperture_rotation_mdeg == expected_rotation
    assert missing_source_land_flashes((layer,), assessment.requirements) == ()


@pytest.mark.parametrize(
    "aperture",
    (
        pytest.param((1.6, 1.0, 0.25, 30.0), id="wrong-angle"),
        pytest.param((1.5, 1.0, 0.25, 45.0), id="wrong-width"),
        pytest.param((1.6, 1.0, 0.2, 45.0), id="wrong-radius"),
    ),
)
def test_rotated_roundrect_outline_mismatch_is_not_a_source_land_match(
    aperture: tuple[float, ...],
) -> None:
    assessment = source_land_assessment(
        (_roundrect_pad(pad_rotation=45_000, land_rotation=45_000),), ()
    )
    layer = GerberLayer(
        name="F.Cu",
        layer="F.Cu",
        features=(
            GerberFeature(
                kind="flash",
                points=((9.0, -10.0),),
                aperture=("RR", aperture),
            ),
        ),
    )

    missing = missing_source_land_flashes((layer,), assessment.requirements)

    assert len(missing) == 1
    assert missing[0].requirement.contact == "J2-1"
    assert missing[0].layers == ("F.Cu",)


@pytest.mark.parametrize(
    ("pad_rotation", "land_rotation", "land_orientation"),
    (
        pytest.param(315_000, 345_000, 345_000, id="pad-315-footprint-30"),
        pytest.param(270_000, 107_600, 287_600, id="pad-270-footprint-17_6"),
    ),
)
def test_unprobed_roundrect_pad_rotation_stays_unreviewed(
    pad_rotation: int, land_rotation: int, land_orientation: int
) -> None:
    assessment = source_land_assessment(
        (
            _roundrect_pad(
                pad_rotation=pad_rotation,
                land_rotation=land_rotation,
                land_orientation=land_orientation,
            ),
        ),
        (),
    )

    assert assessment.requirements == ()
    assert len(assessment.unreviewed) == 1
    assert assessment.unreviewed[0].reason == "unsupported_rotation"
