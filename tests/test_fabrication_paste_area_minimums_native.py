"""Native KiCad controls for authored paste-aperture area minimums."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivityIgnore,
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
_CHAMFER_MINIMUM = FabricationPasteApertureMinimum(
    reference="J3",
    pad="1",
    layer="F.Paste",
    minimum_area_ratio=0.99,
)
_RECTANGULAR_PAD = (
    '(pad "1" smd rect (at 0 0) (size 1.6 1.0) (layers "F.Cu" "F.Paste" "F.Mask") (net 1 "SIGNAL"))'
)
_CHAMFERED_PAD = (
    '(pad "1" smd rect (at 0 0) (size 1.6 1.0) '
    "(chamfer_ratio 0.25) (chamfer top_left) "
    '(layers "F.Cu" "F.Paste" "F.Mask") (net 1 "SIGNAL"))'
)


def _settings(
    *, mode: str = "review", ignores=(), minimum: FabricationPasteApertureMinimum = _MINIMUM
) -> FabricationConnectivitySettings:
    return FabricationConnectivitySettings(
        mode=mode,
        check_raster_phase_stability=False,
        check_solder_paste_aperture_coverage=True,
        paste_aperture_minimums=(minimum,),
        ignores=ignores,
    )


def _shrink_flash_aperture(text: str, x_mm: int, y_mm: int) -> str:
    """Shrink the selected circular aperture used by one exact native flash."""
    command = f"X{x_mm * 1_000_000}Y{-y_mm * 1_000_000}D03*"
    if text.count(command) != 1:
        raise AssertionError(f"expected one native Gerber contact flash {command!r}")
    prefix = text[: text.index(command)]
    selections = re.findall(r"(?m)^D(\d+)\*$", prefix)
    selected = next((int(code) for code in reversed(selections) if int(code) >= 10), None)
    if selected is None:
        raise AssertionError("native paste flash has no selected aperture")
    definition = re.compile(rf"%ADD{selected}C,([0-9]+(?:\.[0-9]+)?)\*%")
    matches = tuple(definition.finditer(text))
    if len(matches) != 1 or float(matches[0].group(1)) != pytest.approx(1.2):
        raise AssertionError("expected the source-sized 1.2 mm circular paste aperture")
    match = matches[0]
    replacement = match.group(0).replace(match.group(1), "0.3", 1)
    return text[: match.start()] + replacement + text[match.end() :]


def _shrink_freepoly_aperture(text: str, scale: float) -> str:
    """Scale exactly one KiCad FreePoly aperture polygon around its origin."""
    prefix = "%AMFreePoly0*\n"
    if text.count(prefix) != 1 or not 0 < scale < 1:
        raise AssertionError("expected one bounded KiCad FreePoly macro and a shrink scale")
    start = text.index(prefix) + len(prefix)
    end = text.index("*%", start)
    fields = text[start:end].split(",")
    if len(fields) < 10 or fields[:2] != ["4", "1"] or fields[-1] != "$1":
        raise AssertionError("unexpected KiCad FreePoly macro format")
    vertex_count = int(fields[2])
    coordinates = tuple(float(value) for value in fields[3:-1])
    if len(coordinates) % 2:
        raise AssertionError("FreePoly macro has an unmatched coordinate")
    points = tuple(zip(coordinates[::2], coordinates[1::2], strict=True))
    while len(points) > vertex_count and points[-1] == points[-2] == points[0]:
        points = points[:-1]
    if len(points) != vertex_count or points[0] != points[-1]:
        raise AssertionError("FreePoly macro does not contain the declared vertex count")
    scaled = ",".join(f"{value * scale:.6f}" for value in coordinates)
    return (
        text[:start]
        + fields[0]
        + ","
        + fields[1]
        + ","
        + fields[2]
        + ","
        + scaled
        + ",$1"
        + text[end:]
    )


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_centered_but_undersized_paste_opening_is_contract_review(
    tmp_path: Path, version: str
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    board.write_text(_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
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
    settings = _settings()
    control = analyze_fabrication_connectivity(board, output_directory, settings)

    assert control.status == "PASS"
    assert control.solder_paste_aperture_coverage == "complete"
    assert control.paste_aperture_minimum_coverage == "complete"
    assert control.paste_aperture_minimums_declared == 1
    assert control.paste_aperture_minimums_checked == 1
    assert control.findings == ()

    paste_gerber = output_directory / "board-F_Paste.gbr"
    original = paste_gerber.read_text(encoding="utf-8")
    shrunk = _shrink_flash_aperture(original, 9, 10)
    paste_gerber.write_text(shrunk, encoding="utf-8")
    report = analyze_fabrication_connectivity(board, output_directory, settings)
    repeated = analyze_fabrication_connectivity(board, output_directory, settings)

    assert report == repeated
    assert report.status == "REVIEW"
    assert report.solder_paste_aperture_coverage == "complete"
    assert report.paste_aperture_minimum_coverage == "complete"
    assert report.unsupported_reasons == ()
    assert len(report.findings) == 1
    finding = report.findings[0]
    assert finding.code == "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA"
    assert finding.contacts == ("J2-1",)
    assert finding.paste_area_evidence is not None
    assert finding.paste_area_evidence.observed_area_ratio == pytest.approx(0.0625)
    assert finding.paste_area_evidence.minimum_area_ratio == 0.5

    blocked = analyze_fabrication_connectivity(board, output_directory, _settings(mode="block"))
    ignored = analyze_fabrication_connectivity(
        board,
        output_directory,
        _settings(
            mode="block",
            ignores=(
                FabricationConnectivityIgnore(
                    fingerprint=finding.fingerprint,
                    reason="synthetic authored paste-area exception",
                ),
            ),
        ),
    )
    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert ignored.ignored_findings == (finding,)

    paste_gerber.write_text(remove_native_gerber_flash(original, 9, 10), encoding="utf-8")
    missing = analyze_fabrication_connectivity(board, output_directory, settings)
    assert missing.status == "REVIEW"
    assert missing.solder_paste_aperture_coverage == "complete"
    assert missing.paste_aperture_minimum_coverage == "complete"
    assert [item.code for item in missing.findings] == ["SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA"]
    assert missing.findings[0].paste_area_evidence is not None
    assert missing.findings[0].paste_area_evidence.observed_area_ratio == 0


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_roundrect_paste_opening_has_measurable_source_area(
    tmp_path: Path, version: str
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    circular_pad = (
        '(pad "1" smd circle (at 0 0) (size 1.2 1.2) '
        '(layers "F.Cu" "F.Paste" "F.Mask") (net 1 "SIGNAL"))'
    )
    roundrect_pad = (
        '(pad "1" smd roundrect (at 0 0) (size 1.2 1.2) '
        '(roundrect_rratio 0.25) (layers "F.Cu" "F.Paste" "F.Mask") '
        '(net 1 "SIGNAL"))'
    )
    if source.count(circular_pad) != 1:
        raise AssertionError("expected one source-sized circular J2 pad")
    board.write_text(source.replace(circular_pad, roundrect_pad, 1), encoding="utf-8")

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
    report = analyze_fabrication_connectivity(board, output_directory, _settings())

    assert report.status == "PASS", report.unsupported_reasons
    assert report.solder_paste_aperture_coverage == "complete"
    assert report.paste_aperture_minimum_coverage == "complete"
    assert report.paste_aperture_minimums_checked == 1
    assert report.paste_aperture_minimums_unreviewed == 0
    assert report.findings == ()

    paste_gerber = output_directory / "board-F_Paste.gbr"
    original = paste_gerber.read_text(encoding="utf-8")
    aperture = re.search(r"(?m)^%ADD([0-9]+)RoundRect,([^*]+)\*%$", original)
    if aperture is None:
        raise AssertionError("native paste export has no rounded-rectangle aperture")
    if re.search(r"(?m)^%ADD[0-9]+RoundRect,[^*]+\*%$", original).group(0) != aperture.group(0):
        raise AssertionError("native paste export has ambiguous rounded-rectangle apertures")
    undersized = (
        f"%ADD{aperture.group(1)}RoundRect,"
        "0.150000X-0.150000X-0.150000X0.150000X-0.150000X"
        "0.150000X0.150000X-0.150000X0.150000X0*%"
    )
    paste_gerber.write_text(original.replace(aperture.group(0), undersized, 1), encoding="utf-8")
    fault = analyze_fabrication_connectivity(board, output_directory, _settings())

    assert fault.status == "REVIEW"
    assert fault.solder_paste_aperture_coverage == "complete"
    assert fault.paste_aperture_minimum_coverage == "complete"
    assert len(fault.findings) == 1
    finding = fault.findings[0]
    assert finding.code == "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA"
    assert finding.paste_area_evidence is not None
    assert finding.paste_area_evidence.source_shape == "roundrect"
    assert finding.paste_area_evidence.observed_area_ratio == pytest.approx(0.25)


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_chamfered_paste_area_minimum_is_measured_and_configurable(
    tmp_path: Path, version: str
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    if source.count(_RECTANGULAR_PAD) != 1:
        raise AssertionError("expected one tooling-owned rectangular J3 pad")
    board.write_text(source.replace(_RECTANGULAR_PAD, _CHAMFERED_PAD, 1), encoding="utf-8")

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
    settings = _settings(minimum=_CHAMFER_MINIMUM)
    control = analyze_fabrication_connectivity(board, output_directory, settings)
    repeated_control = analyze_fabrication_connectivity(board, output_directory, settings)

    assert control == repeated_control
    assert control.solder_paste_aperture_coverage == "complete"
    assert control.paste_aperture_minimum_coverage == "complete"
    assert control.paste_aperture_minimums_checked == 1
    assert control.paste_aperture_minimums_unreviewed == 0
    assert "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA" not in {
        finding.code for finding in control.findings
    }

    paste_gerber = output_directory / "board-F_Paste.gbr"
    original = paste_gerber.read_text(encoding="utf-8")
    paste_gerber.write_text(_shrink_freepoly_aperture(original, 0.5), encoding="utf-8")
    fault = analyze_fabrication_connectivity(board, output_directory, settings)
    repeated_fault = analyze_fabrication_connectivity(board, output_directory, settings)

    assert fault == repeated_fault
    assert fault.status == "REVIEW"
    assert fault.solder_paste_aperture_coverage == "complete"
    assert fault.paste_aperture_minimum_coverage == "complete"
    assert fault.paste_aperture_minimums_checked == 1
    assert fault.paste_aperture_minimums_unreviewed == 0
    finding = next(
        item for item in fault.findings if item.code == "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA"
    )
    assert finding.contacts == ("J3-1",)
    assert finding.paste_area_evidence is not None
    assert finding.paste_area_evidence.source_shape == "chamfered_rect"
    assert finding.paste_area_evidence.observed_area_ratio < _CHAMFER_MINIMUM.minimum_area_ratio

    blocked = analyze_fabrication_connectivity(
        board, output_directory, _settings(mode="block", minimum=_CHAMFER_MINIMUM)
    )
    ignored = analyze_fabrication_connectivity(
        board,
        output_directory,
        _settings(
            mode="block",
            minimum=_CHAMFER_MINIMUM,
            ignores=(
                FabricationConnectivityIgnore(
                    fingerprint=finding.fingerprint,
                    reason="synthetic exact-fingerprint paste minimum exception",
                ),
            ),
        ),
    )
    assert blocked.status == "FAIL"
    assert finding in ignored.ignored_findings
    assert all(item.code != "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA" for item in ignored.findings)
