"""Opt-in source-pad to Gerber solder-paste aperture coverage."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import (
    UnsupportedFabricationFormat,
    classify_solder_paste_files,
    parse_gerber,
)
from kicad_tooling.hwrepo.fabrication_artwork_models import GerberFeature, GerberLayer
from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_apertures import (
    evaluate_fabrication_apertures,
)
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivityIgnore,
    FabricationConnectivitySettings,
)
from kicad_tooling.hwrepo.fabrication_contact_paste import (
    SourcePasteOpeningRequirement,
    missing_source_paste_openings,
    source_paste_assessment,
)
from kicad_tooling.hwrepo.fabrication_contact_source import source_component_pads
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from tests.fabrication_aperture_support import remove_aperture, write_aperture_layer
from tests.fabrication_connectivity_support import write_synthetic_fabrication

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-connectivity"
_SMD_BOARD = _FIXTURES / "multilayer/four-layer-smd-paste-aperture.kicad_pcb"
_PASTE_CONTACTS = ((5_000_000, -5_000_000), (7_000_000, -5_000_000))


def _settings(**changes: object) -> FabricationConnectivitySettings:
    return FabricationConnectivitySettings(
        check_raster_phase_stability=False,
        check_solder_paste_aperture_coverage=True,
        **changes,
    )


def _synthetic_result(
    directory: Path,
    *,
    paste_contacts: tuple[tuple[int, int], ...] | None,
    include_source_paste: bool = True,
):
    directory.mkdir(parents=True, exist_ok=True)
    board, fabrication = write_synthetic_fabrication(directory)
    source = board.read_text(encoding="utf-8")
    if include_source_paste:
        pad_layers = '"F.Cu" "F.Mask"'
        assert source.count(pad_layers) == 2
        source = source.replace(pad_layers, '"F.Cu" "F.Mask" "F.Paste"')
        board.write_text(source, encoding="utf-8")
    if paste_contacts is not None:
        write_aperture_layer(fabrication, "top", "paste", paste_contacts)
    return analyze_fabrication_connectivity(board, fabrication, _settings())


def test_source_paste_scope_uses_explicit_front_and_back_layer_assignments() -> None:
    pads = source_component_pads(_SMD_BOARD.read_text(encoding="utf-8"))

    assessment = source_paste_assessment(pads)

    assert assessment.required_layers == ("F.Paste", "B.Paste")
    assert tuple((item.contact, item.layer) for item in assessment.requirements) == (
        ("J2-1", "F.Paste"),
        ("J3-1", "F.Paste"),
        ("J4-1", "B.Paste"),
    )
    assert assessment.unreviewed == ()


def test_source_wildcard_and_custom_padstack_paste_scope_is_explicit(
    tmp_path: Path,
) -> None:
    source = _SMD_BOARD.read_text(encoding="utf-8")
    wildcard_source = source.replace('"*.Cu" "*.Mask"', '"*.Cu" "*.Mask" "*.Paste"', 1)
    assert wildcard_source != source
    pads = source_component_pads(wildcard_source)
    wildcard = source_paste_assessment((pads[0],))
    assert tuple((item.contact, item.layer) for item in wildcard.requirements) == (
        ("J1-1", "B.Paste"),
        ("J1-1", "F.Paste"),
    )

    custom = source_paste_assessment((replace(pads[1], has_custom_padstack=True),))
    assert custom.requirements == ()
    assert tuple((item.contact, item.reason) for item in custom.unreviewed) == (
        ("J2-1", "custom_padstack"),
    )
    unresolved = source_paste_assessment((replace(pads[1], paste_layers_known=False),))
    assert tuple((item.contact, item.reason) for item in unresolved.unreviewed) == (
        ("J2-1", "paste_layers_unresolved"),
    )
    paste_layer = write_aperture_layer(tmp_path, "top", "paste", ())
    coverage = evaluate_fabrication_apertures(
        (paste_layer,),
        (replace(pads[1], has_custom_padstack=True),),
        check_mask=False,
        check_paste=True,
    )
    assert coverage.paste_coverage == "partial"
    assert coverage.paste_checked == 0
    assert coverage.paste_unreviewed == 1


def test_paste_classifier_requires_positive_polarity_and_each_declared_side(
    tmp_path: Path,
) -> None:
    top = write_aperture_layer(tmp_path, "top", "paste", ())
    bottom = write_aperture_layer(tmp_path, "bottom", "paste", ())

    selected = classify_solder_paste_files((bottom, top), ("F.Paste", "B.Paste"))

    assert tuple((layer, path) for path, layer in selected) == (
        ("F.Paste", top),
        ("B.Paste", bottom),
    )
    assert tuple(parse_gerber(path, layer).layer for path, layer in selected) == (
        "F.Paste",
        "B.Paste",
    )
    top.write_text(
        top.read_text(encoding="utf-8").replace("Positive", "Negative"), encoding="utf-8"
    )
    with pytest.raises(UnsupportedFabricationFormat, match="positive polarity"):
        classify_solder_paste_files((top, bottom), ("F.Paste", "B.Paste"))
    with pytest.raises(UnsupportedFabricationFormat, match="F.Paste"):
        classify_solder_paste_files((bottom,), ("F.Paste", "B.Paste"))


def test_centered_flash_and_filled_region_cover_a_source_paste_center(
    tmp_path: Path,
) -> None:
    requirement = SourcePasteOpeningRequirement("J1-1", "SIGNAL", 5_000_000, -5_000_000, "F.Paste")
    centered = parse_gerber(
        write_aperture_layer(tmp_path, "top", "paste", ((5_000_000, -5_000_000),)),
        "F.Paste",
    )
    region = GerberLayer(
        "region.gbr",
        "F.Paste",
        (
            GerberFeature(
                "region",
                ((4.0, -6.0), (6.0, -6.0), (6.0, -4.0), (4.0, -4.0)),
            ),
        ),
    )

    assert missing_source_paste_openings((centered,), (requirement,)) == ()
    assert missing_source_paste_openings((region,), (requirement,)) == ()


def test_missing_paste_center_follows_review_block_ignore_policy(tmp_path: Path) -> None:
    control = _synthetic_result(tmp_path / "fault", paste_contacts=_PASTE_CONTACTS)

    assert control.status == "PASS"
    assert control.solder_paste_aperture_coverage == "complete"
    assert control.solder_paste_apertures_checked == 2
    assert control.solder_paste_apertures_unreviewed == 0
    assert control.findings == ()

    paste = tmp_path / "fault/fabrication/board-F_Paste.gbr"
    remove_aperture(paste, 7_000_000, -5_000_000)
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
    assert finding.code == "SOURCE_PASTE_APERTURE_MISSING"
    assert finding.contacts == ("J1-2",)
    assert finding.missing_layers == ("F.Paste",)
    assert finding.location_mm == (7.0, -5.0)
    assert "fabrication/board-F_Paste.gbr" in fault.artifact_sha256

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
                    reason="synthetic exact-fingerprint paste-opening exception",
                ),
            ),
        ),
    )
    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert ignored.ignored_findings == (finding,)


def test_no_source_paste_assignment_needs_no_opening_and_missing_gerber_is_unavailable(
    tmp_path: Path,
) -> None:
    no_source_layer = _synthetic_result(
        tmp_path / "no-paste", paste_contacts=None, include_source_paste=False
    )
    assert no_source_layer.status == "PASS"
    assert no_source_layer.solder_paste_aperture_coverage == "complete"
    assert no_source_layer.solder_paste_apertures_checked == 0

    missing = _synthetic_result(tmp_path / "missing-gerber", paste_contacts=None)
    assert missing.status == "UNSUPPORTED"
    assert missing.solder_paste_aperture_coverage == "unavailable"
    assert any("solder-paste coverage requires" in reason for reason in missing.unsupported_reasons)


def test_disabled_paste_check_keeps_legacy_artifact_selection(tmp_path: Path) -> None:
    board, fabrication = write_synthetic_fabrication(tmp_path)

    result = analyze_fabrication_connectivity(
        board,
        fabrication,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )

    assert result.solder_paste_aperture_coverage == "disabled"
    assert result.solder_paste_apertures_checked == 0
    assert result.solder_paste_apertures_unreviewed == 0
    assert not any("Paste" in path for path in result.artifact_sha256)


def test_project_must_export_both_outer_paste_layers_when_enabled() -> None:
    common = {"coordinate_origin": "absolute", "supplier_formats": ("ipcd356",)}

    with pytest.raises(ValueError, match="requires F.Paste and B.Paste"):
        ReleaseExportSettings(
            gerber_layers=("F.Cu", "B.Cu", "F.Paste"),
            fabrication_connectivity={"check_solder_paste_aperture_coverage": True},
            **common,
        )

    settings = ReleaseExportSettings(
        gerber_layers=("F.Cu", "B.Cu", "F.Paste", "B.Paste"),
        fabrication_connectivity={"check_solder_paste_aperture_coverage": True},
        **common,
    )
    assert settings.fabrication_connectivity is not None
    assert settings.fabrication_connectivity.check_solder_paste_aperture_coverage is True
