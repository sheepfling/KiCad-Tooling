"""Synthetic source-to-Gerber checks for rotated rectangle and oval lands."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import GerberFeature, GerberLayer
from kicad_tooling.hwrepo.fabrication_contact_land import (
    missing_source_land_flashes,
    source_land_assessment,
)
from kicad_tooling.hwrepo.fabrication_contact_source import SourceComponentPad

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.fabrication_lint,
    pytest.mark.pcb_lint,
]

_PAD_LOCAL_ROTATIONS_MDEG = (1, 17_600, 89_999, 90_000, 90_001, 359_999)
_FOOTPRINT_ROTATIONS_MDEG = (0, 52_500)


@pytest.mark.parametrize("shape", ("rect", "oval"))
@pytest.mark.parametrize("pad_rotation_mdeg", _PAD_LOCAL_ROTATIONS_MDEG)
@pytest.mark.parametrize("footprint_rotation_mdeg", _FOOTPRINT_ROTATIONS_MDEG)
def test_standard_rotated_land_transform_matches_source_flash(
    shape: str,
    pad_rotation_mdeg: int,
    footprint_rotation_mdeg: int,
) -> None:
    world_rotation_mdeg = (pad_rotation_mdeg + footprint_rotation_mdeg) % 360_000
    pad = SourceComponentPad(
        reference="J2",
        number="1",
        net_name="SIGNAL",
        contact_layer="top",
        x_nm=9_000_000,
        y_nm=10_000_000,
        pad_shape=shape,
        size_x_nm=1_600_000,
        size_y_nm=1_000_000,
        pad_rotation_mdeg=pad_rotation_mdeg,
        land_rotation_mdeg=world_rotation_mdeg,
        land_orientation_mdeg=world_rotation_mdeg,
    )

    assessment = source_land_assessment((pad,), ())

    assert assessment.unreviewed == ()
    assert len(assessment.requirements) == 1
    requirement = assessment.requirements[0]
    if pad_rotation_mdeg % 180_000 == 90_000:
        expected_dimensions = (1_000_000, 1_600_000)
        expected_rotation_mdeg = 0
    else:
        expected_dimensions = (1_600_000, 1_000_000)
        expected_rotation_mdeg = pad_rotation_mdeg % 180_000
    assert (requirement.size_x_nm, requirement.size_y_nm) == expected_dimensions
    assert requirement.aperture_rotation_mdeg == expected_rotation_mdeg

    dimensions = tuple(value / 1_000_000 for value in expected_dimensions)
    aperture_dimensions = (
        (*dimensions, expected_rotation_mdeg / 1000) if expected_rotation_mdeg else dimensions
    )
    aperture = ("R" if shape == "rect" else "O", aperture_dimensions)
    feature = GerberFeature(kind="flash", points=((9.0, -10.0),), aperture=aperture)
    layer = GerberLayer(name="F.Cu", layer="F.Cu", features=(feature,))

    assert missing_source_land_flashes((layer,), assessment.requirements) == ()

    fault_layer = GerberLayer(name="F.Cu", layer="F.Cu", features=())
    missing = missing_source_land_flashes((fault_layer,), assessment.requirements)
    assert len(missing) == 1
    assert missing[0].requirement.contact == "J2-1"
    assert missing[0].layers == ("F.Cu",)
