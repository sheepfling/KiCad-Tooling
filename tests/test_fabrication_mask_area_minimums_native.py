"""Exact pinned KiCad mask exports for authored aperture-area requirements."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivitySettings,
    FabricationMaskApertureMinimum,
)
from tests.fabrication_aperture_support import shrink_native_circle_flash_aperture
from tests.fabrication_connectivity_native_support import (
    export_fabrication_outputs,
    export_solder_mask_gerbers,
)
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.fabrication_lint,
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
_MINIMUM = FabricationMaskApertureMinimum(
    reference="J2",
    pad="1",
    layer="F.Mask",
    minimum_area_ratio=0.5,
)


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_centered_but_undersized_mask_opening_is_project_contract_review(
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
    export_solder_mask_gerbers(image, tmp_path, fixture_directory, output_directory, board)
    settings = FabricationConnectivitySettings(
        check_raster_phase_stability=False,
        check_solder_mask_aperture_coverage=True,
        mask_aperture_minimums=(_MINIMUM,),
    )
    control = analyze_fabrication_connectivity(board, output_directory, settings)

    assert control.status == "PASS", control.unsupported_reasons
    assert control.solder_mask_aperture_coverage == "complete"
    assert control.mask_aperture_minimum_coverage == "complete"
    assert control.mask_aperture_minimums_declared == 1
    assert control.mask_aperture_minimums_checked == 1
    assert control.findings == ()

    mask_gerber = output_directory / "board-F_Mask.gbr"
    original = mask_gerber.read_text(encoding="utf-8")
    undersized = shrink_native_circle_flash_aperture(original, 9, 10, expected_diameter_mm=1.2)
    mask_gerber.write_text(undersized, encoding="utf-8")
    report = analyze_fabrication_connectivity(board, output_directory, settings)
    repeated = analyze_fabrication_connectivity(board, output_directory, settings)

    assert report == repeated
    assert report.status == "REVIEW"
    assert report.solder_mask_aperture_coverage == "complete"
    assert report.mask_aperture_minimum_coverage == "complete"
    assert report.unsupported_reasons == ()
    assert len(report.findings) == 1
    finding = report.findings[0]
    assert finding.code == "SOURCE_MASK_APERTURE_BELOW_MINIMUM_AREA"
    assert finding.contacts == ("J2-1",)
    assert finding.mask_area_evidence is not None
    assert finding.mask_area_evidence.observed_area_ratio == pytest.approx(0.0625)
    assert finding.mask_area_evidence.minimum_area_ratio == 0.5
