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


def _settings(*, mode: str = "review", ignores=()) -> FabricationConnectivitySettings:
    return FabricationConnectivitySettings(
        mode=mode,
        check_raster_phase_stability=False,
        check_solder_paste_aperture_coverage=True,
        paste_aperture_minimums=(_MINIMUM,),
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
