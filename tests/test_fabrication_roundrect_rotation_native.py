"""Exact-version native regressions for rotated RoundRect Gerber apertures."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import parse_gerber
from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivitySettings,
    FabricationPasteApertureMinimum,
)
from tests.fabrication_connectivity_native_support import (
    export_fabrication_outputs,
    export_solder_paste_gerbers,
    remove_native_gerber_flash,
)
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_ARTIFACT_CONNECTIVITY") != "1",
        reason="native fabrication artifact checks run in the digest-pinned acceptance lane",
    ),
]

_FIXTURE = Path(__file__).parent / (
    "fixtures/fabrication-connectivity/multilayer/four-layer-smd-paste-aperture.kicad_pcb"
)
_COPPER_LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
_MINIMUM = FabricationPasteApertureMinimum(
    reference="J2",
    pad="1",
    layer="F.Paste",
    minimum_area_ratio=0.5,
)


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
@pytest.mark.parametrize(
    ("pad_rotation_mdeg", "expected_aperture"),
    (
        pytest.param(1, (1.6, 1.0, 0.25, 0.001), id="pad-0_001-degree"),
        pytest.param(17_600, (1.6, 1.0, 0.25, 17.6), id="pad-17_6-degrees"),
        pytest.param(89_999, (1.6, 1.0, 0.25, 89.999), id="before-quarter-turn"),
        pytest.param(90_000, (1.0, 1.6, 0.25), id="quarter-turn"),
        pytest.param(90_001, (1.6, 1.0, 0.25, 90.001), id="after-quarter-turn"),
        pytest.param(359_999, (1.6, 1.0, 0.25, 179.999), id="before-full-turn"),
    ),
)
def test_native_arbitrary_roundrect_rotation_matches_local_aperture(
    tmp_path: Path,
    version: str,
    pad_rotation_mdeg: int,
    expected_aperture: tuple[float, ...],
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    placement = '(footprint "Synthetic:TopCircle" (layer "F.Cu") (at 9 10)'
    circular_pad = (
        '(pad "1" smd circle (at 0 0) (size 1.2 1.2) '
        '(layers "F.Cu" "F.Paste" "F.Mask") (net 1 "SIGNAL"))'
    )
    angle = pad_rotation_mdeg / 1000
    roundrect_pad = (
        f'(pad "1" smd roundrect (at 0 0 {angle:g}) (size 1.6 1.0) '
        '(roundrect_rratio 0.25) (layers "F.Cu" "F.Paste" "F.Mask") '
        '(net 1 "SIGNAL"))'
    )
    assert source.count(placement) == 1
    assert source.count(circular_pad) == 1
    source = source.replace(placement, placement[:-1] + " 52.5)", 1)
    source = source.replace(circular_pad, roundrect_pad, 1)
    board.write_text(source, encoding="utf-8")

    export_fabrication_outputs(
        PINNED_NATIVE_KICAD_IMAGES[version],
        tmp_path,
        fixture_directory,
        output_directory,
        board,
        _COPPER_LAYERS,
    )
    copper = parse_gerber(output_directory / "board-F_Cu.gbr", "F.Cu")
    flashes = tuple(
        feature
        for feature in copper.features
        if feature.kind == "flash" and feature.aperture is not None and feature.aperture[0] == "RR"
    )

    assert len(flashes) == 1
    aperture = flashes[0].aperture
    assert aperture is not None
    assert aperture[1][:3] == pytest.approx(expected_aperture[:3], abs=2e-6)
    if len(expected_aperture) == 4:
        assert aperture[1][3] == pytest.approx(expected_aperture[3], abs=0.001)
    else:
        assert len(aperture[1]) == 3

    report = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )
    assert report.unsupported_reasons == ()
    assert not any(
        finding.code in {"SOURCE_LAND_FLASH_MISSING", "SOURCE_LAND_GEOMETRY_UNREVIEWED"}
        and "J2-1" in finding.contacts
        for finding in report.findings
    )


def _shrink_roundrect_aperture(text: str, scale: float) -> str:
    """Scale one aperture's radius and corner centers around its flash origin."""
    matches = tuple(re.finditer(r"(?m)^%ADD([0-9]+)RoundRect,([^*]+)\*%$", text))
    if len(matches) != 1 or not 0 < scale < 1:
        raise AssertionError("expected one RoundRect aperture and a strict shrink scale")
    match = matches[0]
    fields = match.group(2).split("X")
    if len(fields) != 10 or float(fields[-1]) != 0:
        raise AssertionError("unexpected KiCad RoundRect aperture parameter template")
    scaled = [f"{float(value) * scale:.6f}" for value in fields[:-1]]
    parameters = "X".join((*scaled, fields[-1]))
    replacement = f"%ADD{match.group(1)}RoundRect,{parameters}*%"
    return text[: match.start()] + replacement + text[match.end() :]


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
@pytest.mark.parametrize(
    ("pad_rotation", "footprint_rotation", "expected_aperture"),
    (
        pytest.param(45, 0, (1.6, 1.0, 0.25, 45.0), id="pad-45-degrees"),
        pytest.param(135, 0, (1.6, 1.0, 0.25, 135.0), id="pad-local-135-degrees"),
        pytest.param(90, 0, (1.0, 1.6, 0.25), id="pad-quarter-turn"),
        pytest.param(270, 0, (1.0, 1.6, 0.25), id="pad-three-quarter-turn"),
        pytest.param(270, 30, (1.0, 1.6, 0.25), id="pad-270-footprint-30"),
        pytest.param(180, 0, (1.6, 1.0, 0.25), id="pad-half-turn"),
        pytest.param(0, 0, (1.6, 1.0, 0.25), id="unrotated"),
        pytest.param(0, 45, (1.6, 1.0, 0.25), id="footprint-45-degrees-only"),
        pytest.param(0, 90, (1.6, 1.0, 0.25), id="footprint-quarter-turn-only"),
        pytest.param(0, 180, (1.6, 1.0, 0.25), id="footprint-half-turn-only"),
    ),
)
def test_native_rotated_roundrect_aperture_area_is_measured_and_configurable(
    tmp_path: Path,
    version: str,
    pad_rotation: int,
    footprint_rotation: int,
    expected_aperture: tuple[float, ...],
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    placement = '(footprint "Synthetic:TopCircle" (layer "F.Cu") (at 9 10)'
    circular_pad = (
        '(pad "1" smd circle (at 0 0) (size 1.2 1.2) '
        '(layers "F.Cu" "F.Paste" "F.Mask") (net 1 "SIGNAL"))'
    )
    roundrect_pad = (
        f'(pad "1" smd roundrect (at 0 0 {pad_rotation}) (size 1.6 1.0) '
        '(roundrect_rratio 0.25) (layers "F.Cu" "F.Paste" "F.Mask") '
        '(net 1 "SIGNAL"))'
    )
    assert source.count(placement) == 1
    assert source.count(circular_pad) == 1
    source = source.replace(placement, placement[:-1] + f" {footprint_rotation})", 1)
    source = source.replace(circular_pad, roundrect_pad, 1)
    board.write_text(source, encoding="utf-8")

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    export_fabrication_outputs(
        image,
        tmp_path,
        fixture_directory,
        output_directory,
        board,
        _COPPER_LAYERS,
    )
    export_solder_paste_gerbers(image, tmp_path, fixture_directory, output_directory, board)
    settings = FabricationConnectivitySettings(
        check_solder_paste_aperture_coverage=True,
        paste_aperture_minimums=(_MINIMUM,),
    )
    report = analyze_fabrication_connectivity(board, output_directory, settings)

    assert report.unsupported_reasons == ()
    assert not any(
        finding.code in {"SOURCE_LAND_FLASH_MISSING", "SOURCE_LAND_GEOMETRY_UNREVIEWED"}
        and "J2-1" in finding.contacts
        for finding in report.findings
    )
    assert report.solder_paste_aperture_coverage == "complete"
    assert report.paste_aperture_minimum_coverage == "complete"
    assert report.paste_aperture_minimums_checked == 1
    assert report.paste_aperture_minimums_unreviewed == 0
    assert not any(
        finding.code == "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA" for finding in report.findings
    )

    paste_gerber = output_directory / "board-F_Paste.gbr"
    original = paste_gerber.read_text(encoding="utf-8")
    layer = parse_gerber(paste_gerber, "F.Paste")
    roundrect_features = tuple(
        feature
        for feature in layer.features
        if feature.kind == "flash" and feature.aperture is not None and feature.aperture[0] == "RR"
    )
    assert len(roundrect_features) == 1
    aperture = roundrect_features[0].aperture
    assert aperture is not None
    assert aperture[1] == pytest.approx(expected_aperture, abs=2e-6)

    paste_gerber.write_text(_shrink_roundrect_aperture(original, 0.5), encoding="utf-8")
    fault = analyze_fabrication_connectivity(board, output_directory, settings)

    assert fault.status == "REVIEW"
    assert fault.unsupported_reasons == ()
    findings = tuple(
        finding
        for finding in fault.findings
        if finding.code == "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA"
    )
    assert len(findings) == 1
    assert findings[0].paste_area_evidence is not None
    assert findings[0].paste_area_evidence.source_shape == "roundrect"
    assert findings[0].paste_area_evidence.observed_area_ratio == pytest.approx(0.25, abs=1e-5)


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
@pytest.mark.parametrize(
    ("pad_rotation", "footprint_rotation", "expected_aperture"),
    (
        pytest.param(45, 45, (1.6, 1.0, 0.25, 45.0), id="pad-45-footprint-45"),
        pytest.param(45, 90, (1.6, 1.0, 0.25, 45.0), id="pad-45-footprint-90"),
        pytest.param(45, 135, (1.6, 1.0, 0.25, 45.0), id="pad-45-footprint-135"),
        pytest.param(135, 0, (1.6, 1.0, 0.25, 135.0), id="pad-135-no-footprint"),
        pytest.param(135, 45, (1.6, 1.0, 0.25, 135.0), id="pad-135-footprint-45"),
        pytest.param(135, 90, (1.6, 1.0, 0.25, 135.0), id="pad-135-footprint-90"),
        pytest.param(135, 135, (1.6, 1.0, 0.25, 135.0), id="pad-135-footprint-135"),
        pytest.param(225, 0, (1.6, 1.0, 0.25, 45.0), id="pad-225-no-footprint"),
        pytest.param(225, 45, (1.6, 1.0, 0.25, 45.0), id="pad-225-footprint-45"),
        pytest.param(225, 90, (1.6, 1.0, 0.25, 45.0), id="pad-225-footprint-90"),
        pytest.param(225, 135, (1.6, 1.0, 0.25, 45.0), id="pad-225-footprint-135"),
        pytest.param(270, 0, (1.0, 1.6, 0.25), id="pad-270-no-footprint"),
        pytest.param(270, 45, (1.0, 1.6, 0.25), id="pad-270-footprint-45"),
        pytest.param(270, 90, (1.0, 1.6, 0.25), id="pad-270-footprint-90"),
        pytest.param(270, 135, (1.0, 1.6, 0.25), id="pad-270-footprint-135"),
        pytest.param(270, 180, (1.0, 1.6, 0.25), id="pad-270-footprint-180"),
        pytest.param(270, 225, (1.0, 1.6, 0.25), id="pad-270-footprint-225"),
        pytest.param(270, 270, (1.0, 1.6, 0.25), id="pad-270-footprint-270"),
        pytest.param(270, 315, (1.0, 1.6, 0.25), id="pad-270-footprint-315"),
        pytest.param(270, 30, (1.0, 1.6, 0.25), id="pad-270-footprint-30"),
        pytest.param(270, 17.5, (1.0, 1.6, 0.25), id="pad-270-footprint-17_5"),
        pytest.param(315, 0, (1.6, 1.0, 0.25, 135.0), id="pad-315-no-footprint"),
        pytest.param(315, 45, (1.6, 1.0, 0.25, 135.0), id="pad-315-footprint-45"),
        pytest.param(315, 90, (1.6, 1.0, 0.25, 135.0), id="pad-315-footprint-90"),
        pytest.param(315, 135, (1.6, 1.0, 0.25, 135.0), id="pad-315-footprint-135"),
    ),
)
def test_native_combined_roundrect_rotation_retains_pad_local_aperture(
    tmp_path: Path,
    version: str,
    pad_rotation: int,
    footprint_rotation: float,
    expected_aperture: tuple[float, ...],
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    placement = '(footprint "Synthetic:TopCircle" (layer "F.Cu") (at 9 10)'
    circular_pad = (
        '(pad "1" smd circle (at 0 0) (size 1.2 1.2) '
        '(layers "F.Cu" "F.Paste" "F.Mask") (net 1 "SIGNAL"))'
    )
    roundrect_pad = (
        f'(pad "1" smd roundrect (at 0 0 {pad_rotation}) (size 1.6 1.0) '
        '(roundrect_rratio 0.25) (layers "F.Cu" "F.Paste" "F.Mask") '
        '(net 1 "SIGNAL"))'
    )
    assert source.count(placement) == 1
    assert source.count(circular_pad) == 1
    source = source.replace(placement, placement[:-1] + f" {footprint_rotation})", 1)
    source = source.replace(circular_pad, roundrect_pad, 1)
    board.write_text(source, encoding="utf-8")

    export_fabrication_outputs(
        PINNED_NATIVE_KICAD_IMAGES[version],
        tmp_path,
        fixture_directory,
        output_directory,
        board,
        _COPPER_LAYERS,
    )
    copper = parse_gerber(output_directory / "board-F_Cu.gbr", "F.Cu")
    flashes = tuple(
        feature
        for feature in copper.features
        if feature.kind == "flash" and feature.aperture is not None and feature.aperture[0] == "RR"
    )

    assert len(flashes) == 1
    assert flashes[0].aperture is not None
    assert flashes[0].aperture[1] == pytest.approx(expected_aperture, abs=2e-6)

    settings = FabricationConnectivitySettings(check_raster_phase_stability=False)
    control = analyze_fabrication_connectivity(board, output_directory, settings)
    assert control.unsupported_reasons == ()
    assert not any(
        finding.code in {"SOURCE_LAND_FLASH_MISSING", "SOURCE_LAND_GEOMETRY_UNREVIEWED"}
        and "J2-1" in finding.contacts
        for finding in control.findings
    )

    copper_path = output_directory / "board-F_Cu.gbr"
    original = copper_path.read_text(encoding="utf-8")
    copper_path.write_text(remove_native_gerber_flash(original, 9.0, 10.0), encoding="utf-8")
    fault = analyze_fabrication_connectivity(board, output_directory, settings)
    repeated = analyze_fabrication_connectivity(board, output_directory, settings)
    findings = tuple(
        finding
        for finding in fault.findings
        if finding.code == "SOURCE_LAND_FLASH_MISSING" and "J2-1" in finding.contacts
    )

    assert fault == repeated
    assert fault.status == "REVIEW"
    assert fault.unsupported_reasons == ()
    assert len(findings) == 1
    assert findings[0].missing_layers == ("F.Cu",)


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
@pytest.mark.parametrize("pad_rotation", (45, 135, 225, 315))
def test_native_rotated_roundrect_copper_aperture_mismatch_is_reviewed(
    tmp_path: Path, version: str, pad_rotation: int
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    placement = '(footprint "Synthetic:TopCircle" (layer "F.Cu") (at 9 10)'
    circular_pad = (
        '(pad "1" smd circle (at 0 0) (size 1.2 1.2) '
        '(layers "F.Cu" "F.Paste" "F.Mask") (net 1 "SIGNAL"))'
    )
    roundrect_pad = (
        f'(pad "1" smd roundrect (at 0 0 {pad_rotation}) (size 1.6 1.0) '
        '(roundrect_rratio 0.25) (layers "F.Cu" "F.Paste" "F.Mask") '
        '(net 1 "SIGNAL"))'
    )
    assert source.count(placement) == 1
    assert source.count(circular_pad) == 1
    source = source.replace(placement, placement[:-1] + " 0)", 1)
    source = source.replace(circular_pad, roundrect_pad, 1)
    board.write_text(source, encoding="utf-8")

    export_fabrication_outputs(
        PINNED_NATIVE_KICAD_IMAGES[version],
        tmp_path,
        fixture_directory,
        output_directory,
        board,
        _COPPER_LAYERS,
    )
    settings = FabricationConnectivitySettings()
    control = analyze_fabrication_connectivity(board, output_directory, settings)

    assert control.unsupported_reasons == ()
    assert not any(
        finding.code == "SOURCE_LAND_FLASH_MISSING" and "J2-1" in finding.contacts
        for finding in control.findings
    )

    copper_gerber = output_directory / "board-F_Cu.gbr"
    original = copper_gerber.read_text(encoding="utf-8")
    copper_layer = parse_gerber(copper_gerber, "F.Cu")
    assert (
        sum(
            feature.kind == "flash" and feature.aperture is not None and feature.aperture[0] == "RR"
            for feature in copper_layer.features
        )
        == 1
    )
    copper_gerber.write_text(_shrink_roundrect_aperture(original, 0.5), encoding="utf-8")
    fault = analyze_fabrication_connectivity(board, output_directory, settings)

    assert fault.unsupported_reasons == ()
    missing = tuple(
        finding
        for finding in fault.findings
        if finding.code == "SOURCE_LAND_FLASH_MISSING" and "J2-1" in finding.contacts
    )
    assert len(missing) == 1
    assert missing[0].missing_layers == ("F.Cu",)
