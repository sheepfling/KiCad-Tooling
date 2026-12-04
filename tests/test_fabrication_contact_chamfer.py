"""Partial source-bound checks for chamfered rectangular land flashes."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import GerberFeature, GerberLayer, parse_gerber
from kicad_tooling.hwrepo.fabrication_contact_chamfer import (
    ChamferedLandRequirement,
    missing_chamfered_land_flashes,
    review_chamfered_land_outlines,
    source_chamfered_land_requirements,
)
from kicad_tooling.hwrepo.fabrication_contact_source import (
    SourceComponentPad,
    source_component_pads,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]
_GERBER_FIXTURE = Path(__file__).parent / (
    "fixtures/fabrication-connectivity/chamfered-land-top-left-F_Cu.gbr"
)


def _pad(**overrides: object) -> SourceComponentPad:
    values: dict[str, object] = {
        "reference": "J3",
        "number": "1",
        "net_name": "SIGNAL",
        "contact_layer": "top",
        "x_nm": 13_000_000,
        "y_nm": 10_000_000,
        "pad_shape": "rect",
        "size_x_nm": 1_600_000,
        "size_y_nm": 1_000_000,
        "chamfer_ratio": 0.25,
        "chamfer_corners": ("top_left",),
    }
    values.update(overrides)
    return SourceComponentPad(**values)  # type: ignore[arg-type]


def _requirement() -> ChamferedLandRequirement:
    return source_chamfered_land_requirements((_pad(),))[0]


def _feature(
    *,
    center: tuple[float, float] = (13.0, -10.0),
    changed_vertex: int | None = None,
) -> GerberFeature:
    feature = parse_gerber(_GERBER_FIXTURE, "F.Cu").features[0]
    assert feature.aperture is not None
    shape, original = feature.aperture
    coordinates = list(original)
    if changed_vertex is not None:
        coordinates[2 * changed_vertex] += 0.005
    return GerberFeature("flash", (center,), aperture=(shape, tuple(coordinates)))


def _layer(*features: GerberFeature) -> GerberLayer:
    return GerberLayer("F.Cu", "F.Cu", tuple(features))


def test_source_signature_requires_rectangular_unrotated_simple_chamfers() -> None:
    requirements = source_chamfered_land_requirements(
        (
            _pad(),
            _pad(reference="J4", has_custom_padstack=True),
            _pad(reference="J5", land_rotation_mdeg=90_000),
            _pad(reference="J10", land_orientation_mdeg=180_000),
            _pad(reference="J6", chamfer_ratio=None),
            _pad(reference="J7", size_x_nm=None),
            _pad(reference="J8", pad_shape="roundrect"),
            _pad(reference="J9", chamfer_ratio=0.0),
        )
    )

    assert requirements == (_requirement(),)


def test_source_parser_preserves_half_turn_for_asymmetric_chamfer_selection() -> None:
    fixture = Path(__file__).parent / (
        "fixtures/fabrication-connectivity/multilayer/four-layer-smd-land-flash.kicad_pcb"
    )
    board = fixture.read_text(encoding="utf-8")
    placement = '(footprint "Synthetic:TopRectangle" (layer "F.Cu") (at 13 10)'
    rectangular = '(pad "1" smd rect (at 0 0) (size 1.6 1.0)'
    assert board.count(placement) == 1
    assert board.count(rectangular) == 1
    board = board.replace(placement, placement[:-1] + " 180)", 1)
    board = board.replace(
        rectangular,
        rectangular + " (chamfer_ratio 0.25) (chamfer top_left)",
        1,
    )

    pad = next(item for item in source_component_pads(board) if item.reference == "J3")

    assert pad.land_rotation_mdeg == 0
    assert pad.land_orientation_mdeg == 180_000
    assert source_chamfered_land_requirements((pad,)) == ()


def test_native_source_outline_fixture_matches_complete_chamfered_outline() -> None:
    requirement = _requirement()
    feature = _feature()

    reviews = review_chamfered_land_outlines((_layer(feature),), (requirement,))

    assert len(reviews) == 1
    assert reviews[0].status == "matched"
    assert missing_chamfered_land_flashes((_layer(feature),), (requirement,)) == ()


@pytest.mark.parametrize(
    ("features", "expected_status", "missing_flash"),
    (
        ((), "missing", True),
        ((_feature(changed_vertex=3),), "mismatched", False),
        ((_feature(center=(13.00002, -10.0)),), "missing", True),
    ),
)
def test_absent_and_changed_chamfered_outlines_remain_reviewable(
    features: tuple[GerberFeature, ...], expected_status: str, missing_flash: bool
) -> None:
    requirement = _requirement()
    layer = _layer(*features)

    review = review_chamfered_land_outlines((layer,), (requirement,))
    missing = missing_chamfered_land_flashes((layer,), (requirement,))

    assert review[0].status == expected_status
    assert bool(missing) is missing_flash
    if missing_flash:
        assert len(missing) == 1
        assert missing[0].requirement == requirement
        assert missing[0].layers == ("F.Cu",)


def test_gerber_quantization_tolerance_accepts_small_source_bound_rounding() -> None:
    requirement = _requirement()
    rounded = _feature(center=(13.000013, -10.000013))

    assert review_chamfered_land_outlines((_layer(rounded),), (requirement,))[0].status == "matched"
    assert missing_chamfered_land_flashes((_layer(rounded),), (requirement,)) == ()


@pytest.mark.parametrize("reverse", (False, True))
def test_outline_matching_accepts_cyclic_start_and_direction(reverse: bool) -> None:
    requirement = _requirement()
    feature = _feature()
    assert feature.aperture is not None
    shape, coordinates = feature.aperture
    points = tuple(zip(coordinates[::2], coordinates[1::2], strict=True))[:-1]
    if reverse:
        points = tuple(reversed(points))
    rotated = (*points[5:], *points[:5], points[5])
    cyclic_feature = GerberFeature(
        "flash",
        feature.points,
        aperture=(shape, tuple(value for point in rotated for value in point)),
    )

    assert (
        review_chamfered_land_outlines((_layer(cyclic_feature),), (requirement,))[0].status
        == "matched"
    )


def test_ambiguous_coincident_source_pads_are_left_unreviewed() -> None:
    requirements = source_chamfered_land_requirements((_pad(), _pad(reference="J4", number="2")))

    assert len(requirements) == 2
    assert missing_chamfered_land_flashes((_layer(),), requirements) == ()
    assert {item.status for item in review_chamfered_land_outlines((_layer(),), requirements)} == {
        "ambiguous"
    }
