"""Partial source-bound checks for chamfered rectangular land flashes."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import GerberFeature, GerberLayer
from kicad_tooling.hwrepo.fabrication_contact_chamfer import (
    ChamferedLandRequirement,
    missing_chamfered_land_flashes,
    source_chamfered_land_requirements,
)
from kicad_tooling.hwrepo.fabrication_contact_source import (
    SourceComponentPad,
    source_component_pads,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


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
    points: tuple[tuple[float, float], ...] | None = None,
    center: tuple[float, float] = (13.0, -10.0),
) -> GerberFeature:
    outline = points or (
        (-0.8, 0.25),
        (-0.55, 0.5),
        (0.8, 0.5),
        (0.8, -0.5),
        (-0.8, -0.5),
        (-0.8, 0.25),
    )
    coordinates = tuple(value for point in outline for value in point)
    return GerberFeature("flash", (center,), aperture=("FP", coordinates))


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


def test_native_style_signature_matches_source_bounds_and_each_chamfer_edge() -> None:
    requirement = _requirement()
    feature = _feature()

    assert missing_chamfered_land_flashes((_layer(feature),), (requirement,)) == ()


@pytest.mark.parametrize(
    "feature",
    (
        None,
        _feature(
            points=((-0.8, 0.2), (-0.6, 0.5), (0.8, 0.5), (0.8, -0.5), (-0.8, -0.5), (-0.8, 0.2))
        ),
        _feature(center=(13.00002, -10.0)),
    ),
)
def test_missing_or_mismatched_chamfer_signature_is_reported(feature: GerberFeature | None) -> None:
    requirement = _requirement()
    features = () if feature is None else (feature,)

    missing = missing_chamfered_land_flashes((_layer(*features),), (requirement,))

    assert len(missing) == 1
    assert missing[0].requirement == requirement
    assert missing[0].layers == ("F.Cu",)


def test_gerber_quantization_tolerance_accepts_small_source_bound_rounding() -> None:
    requirement = _requirement()
    rounded = _feature(center=(13.000013, -10.000013))

    assert missing_chamfered_land_flashes((_layer(rounded),), (requirement,)) == ()


def test_ambiguous_coincident_source_pads_are_left_unreviewed() -> None:
    requirements = source_chamfered_land_requirements((_pad(), _pad(reference="J4", number="2")))

    assert len(requirements) == 2
    assert missing_chamfered_land_flashes((_layer(),), requirements) == ()
