"""Source-land requirement selection and exact Gerber-flash matching."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import (
    Contact,
    GerberFeature,
    GerberLayer,
    UnsupportedFabricationFormat,
    parse_gerber,
)
from kicad_tooling.hwrepo.fabrication_connectivity_raster import PadAssignment
from kicad_tooling.hwrepo.fabrication_contact_land import (
    MissingSourceLandFlashes,
    SourceLandRequirement,
    missing_source_land_flashes,
    raster_visible_missing_layers,
    source_land_assessment,
    source_land_requirements,
)
from kicad_tooling.hwrepo.fabrication_contact_source import (
    SourceComponentPad,
    source_component_pads,
)
from kicad_tooling.hwrepo.fabrication_via_binding import SourceVia

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


def _flash(x_mm: float, y_mm: float, diameter_mm: float = 1.0) -> GerberFeature:
    return GerberFeature("flash", ((x_mm, y_mm),), aperture=("C", (diameter_mm,)))


def _shaped_flash(
    shape: str, x_mm: float, y_mm: float, size_x_mm: float, size_y_mm: float
) -> GerberFeature:
    return GerberFeature("flash", ((x_mm, y_mm),), aperture=(shape, (size_x_mm, size_y_mm)))


def _layer(name: str, *features: GerberFeature) -> GerberLayer:
    return GerberLayer(name, name, tuple(features))


def test_chamfer_metadata_keeps_source_land_out_of_rectangular_matching() -> None:
    board = Path(__file__).parent / (
        "fixtures/fabrication-connectivity/multilayer/four-layer-smd-land-flash.kicad_pcb"
    )
    source = board.read_text(encoding="utf-8")
    rectangular = '(pad "1" smd rect (at 0 0) (size 1.6 1.0)'
    chamfered = '(pad "1" smd rect (at 0 0) (size 1.6 1.0) (chamfer_ratio 0.25) (chamfer top_left)'
    assert source.count(rectangular) == 1
    pads = source_component_pads(source.replace(rectangular, chamfered, 1))
    pad = next(item for item in pads if item.reference == "J3")

    assessment = source_land_assessment((pad,), ())

    assert pad.chamfer_ratio == 0.25
    assert pad.chamfer_corners == ("top_left",)
    assert assessment.requirements == ()
    assert tuple((item.contact, item.reason) for item in assessment.unreviewed) == (
        ("J3-1", "unsupported_chamfered_pad"),
    )


@pytest.mark.parametrize(
    ("metadata", "message"),
    (
        ("(chamfer top_left_extra)", "chamfer corner"),
        ("(chamfer_ratio 0.5) (chamfer top_left)", "chamfer ratio"),
    ),
)
def test_unsupported_source_chamfer_metadata_fails_closed(metadata: str, message: str) -> None:
    board = Path(__file__).parent / (
        "fixtures/fabrication-connectivity/multilayer/four-layer-smd-land-flash.kicad_pcb"
    )
    source = board.read_text(encoding="utf-8")
    rectangular = '(pad "1" smd rect (at 0 0) (size 1.6 1.0)'
    chamfered = f"{rectangular} {metadata}"
    assert source.count(rectangular) == 1

    with pytest.raises(UnsupportedFabricationFormat, match=message):
        source_component_pads(source.replace(rectangular, chamfered, 1))


def test_requirements_include_only_supported_full_stack_plated_standard_lands() -> None:
    pads = (
        SourceComponentPad(
            "J1",
            "1",
            "SIGNAL",
            "through",
            5_000_000,
            5_000_000,
            drill_plating="plated",
            pad_shape="circle",
            size_x_nm=1_000_000,
            size_y_nm=1_000_000,
            land_rotation_mdeg=45_000,
        ),
        SourceComponentPad(
            "J1",
            "2",
            "SIGNAL",
            "through",
            7_000_000,
            5_000_000,
            drill_plating="plated",
            pad_shape="oval",
            size_x_nm=1_000_000,
            size_y_nm=800_000,
            land_rotation_mdeg=90_000,
            land_orientation_mdeg=90_000,
        ),
        SourceComponentPad(
            "J1",
            "3",
            None,
            None,
            9_000_000,
            5_000_000,
            drill_plating="nonplated",
            pad_shape="circle",
            size_x_nm=1_000_000,
            size_y_nm=1_000_000,
        ),
        SourceComponentPad(
            "J1",
            "4",
            "SIGNAL",
            "through",
            11_000_000,
            5_000_000,
            drill_plating="plated",
            pad_shape="circle",
            size_x_nm=1_000_000,
            size_y_nm=1_000_000,
            has_custom_padstack=True,
        ),
    )
    vias = (SourceVia("SIGNAL", 6_000_000, 5_000_000, 400_000, 800_000),)

    requirements = source_land_requirements(pads, vias)

    assert requirements == (
        SourceLandRequirement(
            "J1-1", "SIGNAL", 5_000_000, -5_000_000, "circle", 1_000_000, 1_000_000
        ),
        SourceLandRequirement("J1-2", "SIGNAL", 7_000_000, -5_000_000, "oval", 800_000, 1_000_000),
        SourceLandRequirement(
            "VIA-via", "SIGNAL", 6_000_000, -5_000_000, "circle", 800_000, 800_000
        ),
    )


def test_surface_mount_requirements_keep_source_outer_copper_access() -> None:
    pads = (
        SourceComponentPad(
            "J2",
            "1",
            "SIGNAL",
            "top",
            9_000_000,
            10_000_000,
            pad_shape="circle",
            size_x_nm=1_200_000,
            size_y_nm=1_200_000,
        ),
        SourceComponentPad(
            "J3",
            "1",
            "SIGNAL",
            "top",
            13_000_000,
            10_000_000,
            pad_shape="rect",
            size_x_nm=1_600_000,
            size_y_nm=1_000_000,
        ),
        SourceComponentPad(
            "J4",
            "1",
            "SIGNAL",
            "bottom",
            17_000_000,
            10_000_000,
            pad_shape="oval",
            size_x_nm=1_600_000,
            size_y_nm=1_000_000,
            land_rotation_mdeg=90_000,
            land_orientation_mdeg=90_000,
        ),
        SourceComponentPad(
            "J5",
            "1",
            "SIGNAL",
            "top",
            21_000_000,
            10_000_000,
            pad_shape="rect",
            size_x_nm=1_600_000,
            size_y_nm=1_000_000,
            has_custom_padstack=True,
        ),
    )

    requirements = source_land_requirements(pads, ())

    assert requirements == (
        SourceLandRequirement(
            "J2-1", "SIGNAL", 9_000_000, -10_000_000, "circle", 1_200_000, 1_200_000, "top"
        ),
        SourceLandRequirement(
            "J3-1", "SIGNAL", 13_000_000, -10_000_000, "rect", 1_600_000, 1_000_000, "top"
        ),
        SourceLandRequirement(
            "J4-1", "SIGNAL", 17_000_000, -10_000_000, "oval", 1_000_000, 1_600_000, "bottom"
        ),
    )


def test_source_pad_parser_preserves_quarter_turn_land_orientations() -> None:
    fixture = Path(__file__).parent / (
        "fixtures/fabrication-connectivity/multilayer/four-layer-shaped-land-flash.kicad_pcb"
    )

    pads = source_component_pads(fixture.read_text(encoding="utf-8"))

    assert [(pad.number, pad.land_rotation_mdeg) for pad in pads] == [
        ("1", 90_000),
        ("2", 0),
        ("3", 90_000),
    ]
    assert [(pad.number, pad.land_orientation_mdeg) for pad in pads] == [
        ("1", 90_000),
        ("2", 0),
        ("3", 90_000),
    ]
    board_text = fixture.read_text(encoding="utf-8")
    footprint_placement = '(footprint "Synthetic:TwoPadConnector" (layer "F.Cu") (at 5 5)'
    assert board_text.count(footprint_placement) == 1
    rotated_board = board_text.replace(
        footprint_placement,
        '(footprint "Synthetic:TwoPadConnector" (layer "F.Cu") (at 5 5 90)',
        1,
    )
    rotated_pads = source_component_pads(rotated_board)
    assert [(pad.number, pad.land_rotation_mdeg) for pad in rotated_pads] == [
        ("1", 0),
        ("2", 90_000),
        ("3", 0),
    ]
    assert [(pad.number, pad.land_orientation_mdeg) for pad in rotated_pads] == [
        ("1", 180_000),
        ("2", 90_000),
        ("3", 180_000),
    ]


@pytest.mark.parametrize("pad_rotation", (45_000, 135_000))
@pytest.mark.parametrize("pad_shape", ("oval", "rect"))
def test_combined_diagonal_pad_rotation_keeps_native_aperture_dimensions(
    pad_rotation: int, pad_shape: str
) -> None:
    pad = SourceComponentPad(
        "J1",
        "1",
        "SIGNAL",
        "through",
        5_000_000,
        5_000_000,
        drill_plating="plated",
        pad_shape=pad_shape,
        size_x_nm=1_600_000,
        size_y_nm=1_000_000,
        land_rotation_mdeg=90_000,
        land_orientation_mdeg=90_000,
        pad_rotation_mdeg=pad_rotation,
    )

    assessment = source_land_assessment((pad,), ())

    assert assessment.unreviewed == ()
    assert len(assessment.requirements) == 1
    requirement = assessment.requirements[0]
    assert (requirement.size_x_nm, requirement.size_y_nm) == (1_600_000, 1_000_000)
    assert requirement.aperture_rotation_mdeg == pad_rotation


def test_source_land_requirements_map_smd_geometry_to_its_outer_layer() -> None:
    fixture = Path(__file__).parent / (
        "fixtures/fabrication-connectivity/multilayer/four-layer-smd-land-flash.kicad_pcb"
    )
    pads = source_component_pads(fixture.read_text(encoding="utf-8"))

    requirements = source_land_requirements(pads, ())

    assert tuple(
        (item.contact, item.contact_layer, item.shape, item.size_x_nm, item.size_y_nm)
        for item in requirements
    ) == (
        ("J1-1", "through", "circle", 1_600_000, 1_600_000),
        ("J2-1", "top", "circle", 1_200_000, 1_200_000),
        ("J3-1", "top", "rect", 1_600_000, 1_000_000),
        ("J4-1", "bottom", "oval", 1_000_000, 1_600_000),
    )


def test_source_flash_must_match_center_and_aperture_size_on_every_layer() -> None:
    requirement = SourceLandRequirement(
        "J1-1", "SIGNAL", 5_000_000, -5_000_000, "circle", 1_000_000, 1_000_000
    )
    layers = (
        _layer("F.Cu", _flash(5.0, -5.0)),
        _layer("In1.Cu", _flash(5.0, -5.0, 0.8)),
        _layer("In2.Cu"),
    )

    missing = missing_source_land_flashes(layers, (requirement,))

    assert len(missing) == 1
    assert missing[0].requirement == requirement
    assert missing[0].layers == ("In1.Cu", "In2.Cu")


def test_surface_mount_flash_requirements_apply_only_to_assigned_outer_layers() -> None:
    top = SourceLandRequirement(
        "J2-1", "SIGNAL", 9_000_000, -10_000_000, "circle", 1_200_000, 1_200_000, "top"
    )
    bottom = SourceLandRequirement(
        "J4-1", "SIGNAL", 17_000_000, -10_000_000, "oval", 1_000_000, 1_600_000, "bottom"
    )
    controls = (
        _layer("F.Cu", _flash(9.0, -10.0, 1.2)),
        _layer("In1.Cu"),
        _layer("In2.Cu"),
        _layer("B.Cu", _shaped_flash("O", 17.0, -10.0, 1.0, 1.6)),
    )

    assert missing_source_land_flashes(controls, (top, bottom)) == ()

    faulted = (
        _layer("F.Cu"),
        controls[1],
        controls[2],
        _layer("B.Cu"),
    )
    missing = missing_source_land_flashes(faulted, (top, bottom))
    assert tuple((item.requirement.contact, item.layers) for item in missing) == (
        ("J2-1", ("F.Cu",)),
        ("J4-1", ("B.Cu",)),
    )


def test_oval_and_rectangular_flashes_match_source_shape_and_oriented_dimensions() -> None:
    requirements = (
        SourceLandRequirement(
            "J1-1", "SIGNAL", 5_000_000, -5_000_000, "oval", 1_000_000, 1_600_000
        ),
        SourceLandRequirement(
            "J1-2", "SIGNAL", 9_000_000, -5_000_000, "rect", 1_600_000, 1_000_000
        ),
        SourceLandRequirement(
            "J1-3", "SIGNAL", 13_000_000, -5_000_000, "rect", 1_000_000, 1_600_000
        ),
    )
    layer = _layer(
        "In2.Cu",
        _shaped_flash("O", 5.0, -5.0, 1.0, 1.6),
        _shaped_flash("R", 9.0, -5.0, 1.6, 1.0),
        _shaped_flash("R", 13.0, -5.0, 1.0, 1.6),
    )

    assert missing_source_land_flashes((layer,), requirements) == ()
    wrong_shape = _layer("In2.Cu", _shaped_flash("R", 5.0, -5.0, 1.0, 1.6))
    missing = missing_source_land_flashes((wrong_shape,), (requirements[0],))
    assert missing == (MissingSourceLandFlashes(requirements[0], ("In2.Cu",)),)


def test_six_decimal_inch_rounding_is_accepted_but_a_shifted_flash_is_not() -> None:
    requirement = SourceLandRequirement(
        "J1-1", "SIGNAL", 5_000_000, -5_000_000, "circle", 1_000_000, 1_000_000
    )

    within_quantization = _layer("F.Cu", _flash(5.000012, -5.000012, 1.000012))
    outside_quantization = _layer("In1.Cu", _flash(5.000014, -5.0, 1.0))

    missing = missing_source_land_flashes(
        (within_quantization, outside_quantization), (requirement,)
    )

    assert len(missing) == 1
    assert missing[0].layers == ("In1.Cu",)


def test_each_source_contact_requires_its_own_flash_even_at_a_shared_center() -> None:
    first = SourceLandRequirement(
        "J1-1", "SIGNAL", 5_000_000, -5_000_000, "circle", 1_000_000, 1_000_000
    )
    second = SourceLandRequirement(
        "J2-1", "SIGNAL", 5_000_000, -5_000_000, "circle", 1_000_000, 1_000_000
    )
    layer = _layer("F.Cu", _flash(5.0, -5.0))

    missing = missing_source_land_flashes((layer,), (first, second))

    assert len(missing) == 1
    assert missing[0].requirement == second
    assert missing[0].layers == ("F.Cu",)


def test_extra_geometry_does_not_substitute_for_the_source_circle_flash() -> None:
    requirement = SourceLandRequirement(
        "J1-1", "SIGNAL", 5_000_000, -5_000_000, "circle", 1_000_000, 1_000_000
    )
    rectangle = GerberFeature("flash", ((5.0, -5.0),), aperture=("R", (1.0, 1.0)))
    region = GerberFeature("region", ((4.5, -5.0), (5.5, -5.0), (5.0, -4.5), (4.5, -5.0)))

    missing = missing_source_land_flashes((_layer("F.Cu", rectangle, region),), (requirement,))

    assert len(missing) == 1
    assert missing[0].layers == ("F.Cu",)


def test_source_flash_finding_is_limited_to_layers_with_raster_copper() -> None:
    requirement = SourceLandRequirement(
        "J1-1", "SIGNAL", 5_000_000, -5_000_000, "circle", 1_000_000, 1_000_000
    )
    missing = missing_source_land_flashes((_layer("F.Cu"), _layer("In1.Cu")), (requirement,))[0]
    assignment = PadAssignment(
        Contact("SIGNAL", "J1", "1", 5.0, -5.0, "through", 1.0),
        (7,),
        ("In1.Cu",),
    )

    assert raster_visible_missing_layers(missing, (assignment,)) == ("F.Cu",)


def test_source_flash_finding_defers_to_layer_presence_when_raster_sees_no_copper() -> None:
    requirement = SourceLandRequirement(
        "J1-1", "SIGNAL", 5_000_000, -5_000_000, "circle", 1_000_000, 1_000_000
    )
    missing = missing_source_land_flashes((_layer("F.Cu"), _layer("In1.Cu")), (requirement,))[0]
    assignment = PadAssignment(
        Contact("SIGNAL", "J1", "1", 5.0, -5.0, "through", 1.0),
        (),
        ("F.Cu", "In1.Cu"),
    )

    assert raster_visible_missing_layers(missing, (assignment,)) == ()


def test_inch_aperture_is_normalized_before_source_land_comparison(tmp_path: Path) -> None:
    gerber = tmp_path / "board-F_Cu.gbr"
    gerber.write_text(
        "%FSLAX46Y46*%\n%MOIN*%\n%ADD10C,0.039370*%\nD10*\nX5000000Y-5000000D03*\nM02*\n",
        encoding="utf-8",
    )
    layer = parse_gerber(gerber, "F.Cu")
    requirement = SourceLandRequirement(
        "J1-1", "SIGNAL", 127_000_000, -127_000_000, "circle", 1_000_000, 1_000_000
    )

    aperture = layer.features[0].aperture
    assert aperture is not None
    assert aperture[0] == "C"
    assert aperture[1] == pytest.approx((0.999998,))
    assert missing_source_land_flashes((layer,), (requirement,)) == ()
