"""Opt-in source-pad to Gerber solder-mask opening coverage."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import (
    UnsupportedFabricationFormat,
    classify_solder_mask_files,
    parse_gerber,
)
from kicad_tooling.hwrepo.fabrication_artwork_models import GerberFeature, GerberLayer
from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivityIgnore,
    FabricationConnectivitySettings,
)
from kicad_tooling.hwrepo.fabrication_contact_mask import (
    SourceMaskOpeningRequirement,
    missing_source_mask_openings,
    source_mask_assessment,
)
from kicad_tooling.hwrepo.fabrication_contact_source import source_component_pads
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from tests.fabrication_aperture_support import remove_aperture, write_aperture_layer
from tests.fabrication_connectivity_support import write_synthetic_fabrication

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.fabrication_lint,
    pytest.mark.pcb_lint,
]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-connectivity"
_SMD_BOARD = _FIXTURES / "multilayer/four-layer-smd-land-flash.kicad_pcb"


def _settings(**changes: object) -> FabricationConnectivitySettings:
    return FabricationConnectivitySettings(
        check_raster_phase_stability=False,
        check_solder_mask_aperture_coverage=True,
        **changes,
    )


def _synthetic_result(
    directory: Path,
    *,
    mask_contacts: tuple[tuple[int, int], ...] | None = (
        (5_000_000, -5_000_000),
        (7_000_000, -5_000_000),
    ),
    settings: FabricationConnectivitySettings | None = None,
):
    directory.mkdir(parents=True, exist_ok=True)
    board, fabrication = write_synthetic_fabrication(directory)
    if mask_contacts is not None:
        write_aperture_layer(fabrication, "top", "mask", mask_contacts)
    return analyze_fabrication_connectivity(board, fabrication, settings or _settings())


def test_source_mask_scope_uses_explicit_front_and_back_mask_layers() -> None:
    pads = source_component_pads(_SMD_BOARD.read_text(encoding="utf-8"))

    assessment = source_mask_assessment(pads)

    assert assessment.required_layers == ("F.Mask", "B.Mask")
    assert tuple((item.contact, item.layer) for item in assessment.requirements) == (
        ("J1-1", "B.Mask"),
        ("J1-1", "F.Mask"),
        ("J2-1", "F.Mask"),
        ("J3-1", "F.Mask"),
        ("J4-1", "B.Mask"),
    )
    assert assessment.unreviewed == ()


def test_custom_padstack_and_negative_mask_margin_remain_unreviewed() -> None:
    pads = source_component_pads(_SMD_BOARD.read_text(encoding="utf-8"))
    custom = replace(pads[0], has_custom_padstack=True)
    negative = replace(pads[1], solder_mask_margin_nm=-100_000)

    assessment = source_mask_assessment((custom, negative))

    assert assessment.required_layers == ("F.Mask", "B.Mask")
    assert assessment.requirements == ()
    assert tuple((item.contact, item.reason) for item in assessment.unreviewed) == (
        ("J1-1", "custom_padstack"),
        ("J2-1", "negative_mask_margin"),
    )


def test_mask_classifier_requires_each_declared_negative_polarity_layer(
    tmp_path: Path,
) -> None:
    top = write_aperture_layer(tmp_path, "top", "mask", ())
    bottom = write_aperture_layer(tmp_path, "bottom", "mask", ())

    paths = classify_solder_mask_files((bottom, top), ("F.Mask", "B.Mask"))

    assert tuple((layer, path) for path, layer in paths) == (("F.Mask", top), ("B.Mask", bottom))
    parsed = tuple(parse_gerber(path, layer) for path, layer in paths)
    assert tuple(layer.layer for layer in parsed) == ("F.Mask", "B.Mask")
    top.write_text(
        top.read_text(encoding="utf-8").replace("Negative", "Positive"), encoding="utf-8"
    )
    with pytest.raises(UnsupportedFabricationFormat, match="negative polarity"):
        classify_solder_mask_files((top, bottom), ("F.Mask", "B.Mask"))


def test_centered_flash_and_filled_region_cover_a_source_mask_center(tmp_path: Path) -> None:
    requirement = SourceMaskOpeningRequirement("J1-1", "SIGNAL", 5_000_000, -5_000_000, "F.Mask")
    centered = write_aperture_layer(tmp_path, "top", "mask", ((5_000_000, -5_000_000),))
    flash_layer = parse_gerber(centered, "F.Mask")
    region_layer = GerberLayer(
        "region.gbr",
        "F.Mask",
        (
            GerberFeature(
                "region",
                ((4.0, -6.0), (6.0, -6.0), (6.0, -4.0), (4.0, -4.0)),
            ),
        ),
    )

    assert missing_source_mask_openings((flash_layer,), (requirement,)) == ()
    assert missing_source_mask_openings((region_layer,), (requirement,)) == ()


def test_missing_centered_flash_follows_review_block_ignore_policy(tmp_path: Path) -> None:
    result = _synthetic_result(tmp_path / "fault")

    assert result.status == "PASS"
    assert result.solder_mask_aperture_coverage == "complete"
    assert result.solder_mask_apertures_checked == 2
    assert result.solder_mask_apertures_unreviewed == 0

    missing = tmp_path / "fault/fabrication/board-F_Mask.gbr"
    remove_aperture(missing, 7_000_000, -5_000_000)
    fault = analyze_fabrication_connectivity(
        tmp_path / "fault/board.kicad_pcb", tmp_path / "fault/fabrication", _settings()
    )
    repeated = analyze_fabrication_connectivity(
        tmp_path / "fault/board.kicad_pcb", tmp_path / "fault/fabrication", _settings()
    )

    assert fault == repeated
    assert fault.status == "REVIEW"
    assert len(fault.findings) == 1
    finding = fault.findings[0]
    assert finding.code == "SOURCE_MASK_APERTURE_MISSING"
    assert finding.contacts == ("J1-2",)
    assert finding.missing_layers == ("F.Mask",)
    assert finding.location_mm == (7.0, -5.0)

    blocked = analyze_fabrication_connectivity(
        tmp_path / "fault/board.kicad_pcb",
        tmp_path / "fault/fabrication",
        _settings(mode="block"),
    )
    ignored = analyze_fabrication_connectivity(
        tmp_path / "fault/board.kicad_pcb",
        tmp_path / "fault/fabrication",
        _settings(
            mode="block",
            ignores=(
                FabricationConnectivityIgnore(
                    fingerprint=finding.fingerprint,
                    reason="synthetic reviewed mask-layer exception",
                ),
            ),
        ),
    )
    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert ignored.ignored_findings == (finding,)


def test_unmasked_source_pads_are_not_expected_to_have_openings(tmp_path: Path) -> None:
    board, fabrication = write_synthetic_fabrication(tmp_path)
    source = board.read_text(encoding="utf-8").replace('"F.Cu" "F.Mask"', '"F.Cu"')
    board.write_text(source, encoding="utf-8")

    result = analyze_fabrication_connectivity(board, fabrication, _settings())

    assert result.status == "PASS"
    assert result.solder_mask_aperture_coverage == "complete"
    assert result.solder_mask_apertures_checked == 0


def test_missing_required_mask_gerber_is_unavailable_not_a_pass(tmp_path: Path) -> None:
    result = _synthetic_result(tmp_path, mask_contacts=None)

    assert result.status == "UNSUPPORTED"
    assert result.solder_mask_aperture_coverage == "unavailable"
    assert any("solder-mask coverage requires" in reason for reason in result.unsupported_reasons)


def test_project_must_export_both_outer_mask_layers_when_enabled() -> None:
    common = {"coordinate_origin": "absolute", "supplier_formats": ("ipcd356",)}

    with pytest.raises(ValueError, match="requires F.Mask and B.Mask"):
        ReleaseExportSettings(
            gerber_layers=("F.Cu", "B.Cu"),
            fabrication_connectivity={"check_solder_mask_aperture_coverage": True},
            **common,
        )

    settings = ReleaseExportSettings(
        gerber_layers=("F.Cu", "B.Cu", "F.Mask", "B.Mask"),
        fabrication_connectivity={"check_solder_mask_aperture_coverage": True},
        **common,
    )
    assert settings.fabrication_connectivity is not None
    assert settings.fabrication_connectivity.check_solder_mask_aperture_coverage is True


def test_disabled_mask_check_keeps_legacy_inputs_unchanged(tmp_path: Path) -> None:
    board, fabrication = write_synthetic_fabrication(tmp_path)

    result = analyze_fabrication_connectivity(
        board,
        fabrication,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )

    assert result.status == "PASS"
    assert result.solder_mask_aperture_coverage == "disabled"
    assert result.solder_mask_apertures_checked == 0
    assert all("Mask" not in path for path in result.artifact_sha256)
