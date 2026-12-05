"""Project-authored minimum-area checks for solder-paste Gerber openings."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.fabrication_artwork_models import GerberFeature, GerberLayer
from kicad_tooling.hwrepo.fabrication_connectivity_apertures import (
    evaluate_fabrication_apertures,
)
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivitySettings,
    FabricationPasteApertureMinimum,
)
from kicad_tooling.hwrepo.fabrication_contact_source import (
    SourceComponentPad,
    kicad_roundrect_radius_nm,
    source_component_pads,
)
from kicad_tooling.hwrepo.fabrication_paste_area_minimums import (
    assess_paste_aperture_minimums,
)
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from tests.fabrication_aperture_support import write_aperture_layer

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.fabrication_lint,
    pytest.mark.pcb_lint,
]

_BOARD = Path(__file__).parent / (
    "fixtures/fabrication-connectivity/multilayer/four-layer-smd-paste-aperture.kicad_pcb"
)


def _pads() -> tuple[SourceComponentPad, ...]:
    return source_component_pads(_BOARD.read_text(encoding="utf-8"))


def _minimum(
    reference: str = "J2",
    pad: str = "1",
    layer: Literal["F.Paste", "B.Paste"] = "F.Paste",
    ratio: float = 0.5,
) -> FabricationPasteApertureMinimum:
    return FabricationPasteApertureMinimum(
        reference=reference,
        pad=pad,
        layer=layer,
        minimum_area_ratio=ratio,
    )


def test_circular_flash_area_is_compared_to_project_minimum() -> None:
    pads = _pads()
    pad = next(item for item in pads if item.reference == "J2")
    layer = GerberLayer(
        "paste.gbr",
        "F.Paste",
        (GerberFeature("flash", ((9.0, -10.0),), aperture=("C", (0.3,))),),
    )

    observation = assess_paste_aperture_minimums((layer,), pads, (_minimum(),))[0]

    assert observation.unreviewed_reason is None
    assert observation.source_shape == "circle"
    assert observation.source_area_mm2 == pytest.approx(3.141592653589793 * 1.2**2 / 4)
    assert observation.aperture_area_mm2 == pytest.approx(3.141592653589793 * 0.3**2 / 4)
    assert observation.observed_area_ratio == pytest.approx(0.0625)
    assert observation.observed_area_ratio < observation.requirement.minimum_area_ratio
    assert pad.x_nm == 9_000_000 and pad.y_nm == 10_000_000


@pytest.mark.parametrize(
    ("pad_reference", "feature", "expected_ratio"),
    (
        (
            "J3",
            GerberFeature("flash", ((13.0, -10.0),), aperture=("R", (1.0, 1.0))),
            1.0 / 1.6,
        ),
        (
            "J4",
            GerberFeature("flash", ((17.0, -10.0),), aperture=("O", (0.6, 0.3))),
            (0.3 * 0.3 + 3.141592653589793 * 0.3**2 / 4) / (0.6 + 3.141592653589793 / 4),
        ),
        (
            "J2",
            GerberFeature("flash", ((9.0, -10.0),), aperture=("P", (1.0, 6.0))),
            6 * 1.0**2 * 0.8660254037844386 / 8 / (3.141592653589793 * 1.2**2 / 4),
        ),
    ),
)
def test_supported_pad_and_gerber_shapes_have_deterministic_area(
    pad_reference: str,
    feature: GerberFeature,
    expected_ratio: float,
) -> None:
    pads = _pads()
    layer_name: Literal["F.Paste", "B.Paste"] = "B.Paste" if pad_reference == "J4" else "F.Paste"
    layer = GerberLayer("paste.gbr", layer_name, (feature,))

    observation = assess_paste_aperture_minimums(
        (layer,), pads, (_minimum(reference=pad_reference, layer=layer_name),)
    )[0]

    assert observation.unreviewed_reason is None
    assert observation.observed_area_ratio == pytest.approx(expected_ratio)
    assert observation.source_area_mm2 is not None
    assert observation.aperture_area_mm2 is not None


def test_closed_region_area_is_measured_without_pixel_rasterization() -> None:
    pads = _pads()
    layer = GerberLayer(
        "paste.gbr",
        "F.Paste",
        (
            GerberFeature(
                "region",
                ((12.5, -10.25), (13.5, -10.25), (13.5, -9.75), (12.5, -9.75), (12.5, -10.25)),
            ),
        ),
    )

    observation = assess_paste_aperture_minimums(
        (layer,), pads, (_minimum(reference="J3", ratio=0.1),)
    )[0]

    assert observation.unreviewed_reason is None
    assert observation.aperture_area_mm2 == pytest.approx(0.5)
    assert observation.observed_area_ratio == pytest.approx(0.5 / 1.6)


def test_roundrect_source_ratio_is_parsed_and_area_is_measured() -> None:
    source = _BOARD.read_text(encoding="utf-8")
    circle = (
        '(pad "1" smd circle (at 0 0) (size 1.2 1.2) '
        '(layers "F.Cu" "F.Paste" "F.Mask") (net 1 "SIGNAL"))'
    )
    roundrect = (
        '(pad "1" smd roundrect (at 0 0) (size 1.2 1.2) '
        '(roundrect_rratio 0.25) (layers "F.Cu" "F.Paste" "F.Mask") '
        '(net 1 "SIGNAL"))'
    )
    assert source.count(circle) == 1
    pads = source_component_pads(source.replace(circle, roundrect, 1))
    target = next(item for item in pads if item.reference == "J2")
    paste_target = replace(target, paste_layers=("F.Paste",))
    layer = GerberLayer(
        "paste.gbr",
        "F.Paste",
        (GerberFeature("flash", ((9.0, -10.0),), aperture=("R", (1.2, 0.8))),),
    )

    observation = assess_paste_aperture_minimums((layer,), (paste_target,), (_minimum(),))[0]

    rounded_radius_mm = 1.2 * 0.25
    expected_area = 1.2 * 1.2 - (4 - 3.141592653589793) * rounded_radius_mm**2
    assert target.pad_shape == "roundrect"
    assert target.roundrect_rratio == 0.25
    assert observation.unreviewed_reason is None
    assert observation.source_area_mm2 == pytest.approx(expected_area)
    assert observation.aperture_area_mm2 == pytest.approx(0.96)
    assert observation.observed_area_ratio == pytest.approx(0.96 / expected_area)
    assert kicad_roundrect_radius_nm(1_000_001, 1_000_001, 0.5) == 500_001


def test_roundrect_without_a_supported_corner_ratio_remains_unreviewed() -> None:
    target = next(item for item in _pads() if item.reference == "J2")
    roundrect = replace(target, pad_shape="roundrect", roundrect_rratio=None)
    layer = GerberLayer(
        "paste.gbr",
        "F.Paste",
        (GerberFeature("flash", ((9.0, -10.0),), aperture=("C", (1.0,))),),
    )

    observation = assess_paste_aperture_minimums((layer,), (roundrect,), (_minimum(),))[0]

    assert observation.unreviewed_reason == "unsupported_source_roundrect_ratio"


def test_chamfered_source_area_minimum_measures_freepoly_aperture() -> None:
    target = next(item for item in _pads() if item.reference == "J3")
    chamfered = replace(target, chamfer_ratio=0.25, chamfer_corners=("top_left",))
    vertices = (
        (-0.8, 0.25),
        (-0.55, 0.5),
        (0.55, 0.5),
        (0.645671, 0.480970),
        (0.726777, 0.426777),
        (0.780970, 0.345671),
        (0.8, 0.25),
        (0.8, -0.25),
        (0.780970, -0.345671),
        (0.726777, -0.426777),
        (0.645671, -0.480970),
        (0.55, -0.5),
        (-0.55, -0.5),
        (-0.645671, -0.480970),
        (-0.726777, -0.426777),
        (-0.780970, -0.345671),
        (-0.8, -0.25),
        (-0.8, 0.25),
    )
    layer = GerberLayer(
        "paste.gbr",
        "F.Paste",
        (
            GerberFeature(
                "flash",
                ((13.0, -10.0),),
                aperture=("FP", tuple(value for point in vertices for value in point)),
            ),
        ),
    )

    observation = assess_paste_aperture_minimums(
        (layer,), (chamfered,), (_minimum("J3", ratio=0.99),)
    )[0]

    assert observation.unreviewed_reason is None
    assert observation.source_shape == "chamfered_rect"
    assert observation.source_area_mm2 == pytest.approx(1.528512155637)
    assert observation.aperture_area_mm2 == pytest.approx(1.524756503969)
    assert observation.observed_area_ratio == pytest.approx(0.997542936342)
    assert observation.observed_area_ratio >= observation.requirement.minimum_area_ratio


def test_chamfered_rectangle_without_ratio_remains_unreviewed() -> None:
    target = next(item for item in _pads() if item.reference == "J3")
    chamfered = replace(target, chamfer_corners=("top_left",))
    layer = GerberLayer("paste.gbr", "F.Paste", ())

    observation = assess_paste_aperture_minimums((layer,), (chamfered,), (_minimum("J3"),))[0]

    assert observation.unreviewed_reason == "unsupported_source_chamfered_pad"


@pytest.mark.parametrize(
    "corners",
    (
        ("top_left",),
        ("top_left", "top_right"),
        ("top_left", "top_right", "bottom_left"),
        ("top_left", "top_right", "bottom_left", "bottom_right"),
    ),
)
def test_chamfered_source_area_accounts_for_each_selected_corner(
    corners: tuple[str, ...],
) -> None:
    target = next(item for item in _pads() if item.reference == "J3")
    chamfered = replace(target, chamfer_ratio=0.25, chamfer_corners=corners)
    layer = GerberLayer("paste.gbr", "F.Paste", ())

    observation = assess_paste_aperture_minimums((layer,), (chamfered,), (_minimum("J3"),))[0]

    length_squared = 0.25**2
    chamfered_area = len(corners) * length_squared / 2
    rounded_area = (4 - len(corners)) * (1 - 3.141592653589793 / 4) * length_squared
    assert observation.unreviewed_reason is None
    assert observation.source_area_mm2 == pytest.approx(1.6 - chamfered_area - rounded_area)


def test_offset_freepoly_aperture_is_not_counted_as_zero_area() -> None:
    target = next(item for item in _pads() if item.reference == "J3")
    vertices = (-0.8, -0.5, 0.8, -0.5, 0.8, 0.5, -0.8, 0.5, -0.8, -0.5)
    layer = GerberLayer(
        "paste.gbr",
        "F.Paste",
        (
            GerberFeature(
                "flash",
                ((14.0, -10.0),),
                aperture=("FP", vertices),
            ),
        ),
    )

    observation = assess_paste_aperture_minimums((layer,), (target,), (_minimum("J3"),))[0]

    assert observation.unreviewed_reason == "offset_or_segmented_apertures"
    assert observation.aperture_area_mm2 is None


def test_custom_unsupported_and_ambiguous_pads_remain_unreviewed() -> None:
    pads = _pads()
    target = next(item for item in pads if item.reference == "J2")
    layer = GerberLayer("paste.gbr", "F.Paste", ())

    observations = assess_paste_aperture_minimums(
        (layer,),
        (
            replace(target, has_custom_padstack=True),
            replace(target, pad_shape="roundrect", has_custom_padstack=False),
        ),
        (_minimum(),),
    )
    absent = assess_paste_aperture_minimums((layer,), (), (_minimum(),))[0]

    assert observations[0].unreviewed_reason == "source_pad_missing_or_ambiguous"
    assert absent.unreviewed_reason == "source_pad_missing_or_ambiguous"
    assert (
        assess_paste_aperture_minimums(
            (layer,), (replace(target, has_custom_padstack=True),), (_minimum(),)
        )[0].unreviewed_reason
        == "custom_padstack"
    )
    assert (
        assess_paste_aperture_minimums(
            (layer,), (replace(target, pad_shape="trapezoid"),), (_minimum(),)
        )[0].unreviewed_reason
        == "unsupported_source_pad_shape"
    )
    missing = assess_paste_aperture_minimums((layer,), (target,), (_minimum(),))[0]
    assert missing.unreviewed_reason is None
    assert missing.aperture_area_mm2 == 0
    assert missing.observed_area_ratio == 0


def test_nearby_off_center_aperture_is_not_misreported_as_zero_area(tmp_path: Path) -> None:
    pads = _pads()
    target_pad = next(item for item in pads if item.reference == "J2")
    layer = GerberLayer(
        "paste.gbr",
        "F.Paste",
        (GerberFeature("flash", ((9.2, -10.0),), aperture=("C", (0.1,))),),
    )

    observation = assess_paste_aperture_minimums((layer,), pads, (_minimum(),))[0]
    path = write_aperture_layer(
        tmp_path,
        "top",
        "paste",
        ((9_200_000, -10_000_000),),
        diameter_mm=0.1,
    )
    result = evaluate_fabrication_apertures(
        (path,),
        (target_pad,),
        check_mask=False,
        check_paste=True,
        paste_minimums=(_minimum(),),
    )

    assert observation.unreviewed_reason == "offset_or_segmented_apertures"
    assert observation.aperture_area_mm2 is None
    assert result.paste_minimum_coverage == "partial"
    assert result.paste_minimums_checked == 0
    assert result.paste_minimums_unreviewed == 1
    assert [finding.code for finding in result.findings] == ["SOURCE_PASTE_APERTURE_MISSING"]
    assert any("offset_or_segmented_apertures" in item for item in result.unsupported_reasons)


def test_centered_aperture_with_nearby_segment_remains_unreviewed() -> None:
    pads = _pads()
    layer = GerberLayer(
        "paste.gbr",
        "F.Paste",
        (
            GerberFeature("flash", ((9.0, -10.0),), aperture=("C", (0.3,))),
            GerberFeature("flash", ((9.2, -10.0),), aperture=("C", (0.1,))),
        ),
    )

    observation = assess_paste_aperture_minimums((layer,), pads, (_minimum(),))[0]

    assert observation.unreviewed_reason == "offset_or_segmented_apertures"
    assert observation.aperture_area_mm2 is None


def test_integration_reports_below_minimum_with_typed_measurement(tmp_path: Path) -> None:
    pads = _pads()
    path = write_aperture_layer(
        tmp_path,
        "top",
        "paste",
        ((9_000_000, -10_000_000),),
    )
    target_pad = next(item for item in pads if item.reference == "J2")
    result = evaluate_fabrication_apertures(
        (path,),
        (target_pad,),
        check_mask=False,
        check_paste=True,
        paste_minimums=(_minimum(ratio=0.8),),
    )

    assert result.paste_minimum_coverage == "complete"
    assert result.paste_minimums_checked == 1
    assert result.paste_minimums_unreviewed == 0
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.code == "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA"
    assert finding.contacts == ("J2-1",)
    assert finding.paste_area_evidence is not None
    assert finding.paste_area_evidence.layer == "F.Paste"
    assert finding.paste_area_evidence.observed_area_ratio == pytest.approx(0.694444444444)
    assert finding.paste_area_evidence.minimum_area_ratio == 0.8


def test_settings_require_center_coverage_and_unique_minimums() -> None:
    with pytest.raises(ValueError, match="require solder-paste aperture coverage"):
        FabricationConnectivitySettings(paste_aperture_minimums=(_minimum(),))
    with pytest.raises(ValueError, match="unique source pads and layers"):
        FabricationConnectivitySettings(
            check_solder_paste_aperture_coverage=True,
            paste_aperture_minimums=(_minimum(), _minimum(reference="j2")),
        )
    with pytest.raises(ValueError):
        _minimum(ratio=0)


def test_project_manifest_requires_both_paste_exports_for_minimums() -> None:
    common = {"coordinate_origin": "absolute", "supplier_formats": ("ipcd356",)}
    minimum = {
        "reference": "J2",
        "pad": "1",
        "layer": "F.Paste",
        "minimum_area_ratio": 0.5,
    }

    with pytest.raises(ValueError, match="requires F.Paste and B.Paste"):
        ReleaseExportSettings(
            gerber_layers=("F.Cu", "B.Cu", "F.Paste"),
            fabrication_connectivity={
                "check_solder_paste_aperture_coverage": True,
                "paste_aperture_minimums": (minimum,),
            },
            **common,
        )

    exports = ReleaseExportSettings(
        gerber_layers=("F.Cu", "B.Cu", "F.Paste", "B.Paste"),
        fabrication_connectivity={
            "check_solder_paste_aperture_coverage": True,
            "paste_aperture_minimums": (minimum,),
        },
        **common,
    )

    assert exports.fabrication_connectivity is not None
    assert exports.fabrication_connectivity.paste_aperture_minimums == (_minimum(),)
