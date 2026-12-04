"""Pinned native KiCad checks for source-bound solder-mask openings."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivityIgnore,
    FabricationConnectivitySettings,
)
from tests.fabrication_connectivity_native_support import (
    export_fabrication_outputs,
    export_solder_mask_gerbers,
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
    "fixtures/fabrication-connectivity/multilayer/four-layer-smd-land-flash.kicad_pcb"
)
_COPPER_LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_missing_mask_opening_is_source_bound_and_reviewable(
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
    )

    control = analyze_fabrication_connectivity(board, output_directory, settings)

    assert control.status == "PASS"
    assert control.solder_mask_aperture_coverage == "complete"
    assert control.solder_mask_apertures_checked == 5
    assert control.findings == ()

    mask_gerber = output_directory / "board-F_Mask.gbr"
    original = mask_gerber.read_text(encoding="utf-8")
    mask_gerber.write_text(remove_native_gerber_flash(original, 9, 10), encoding="utf-8")
    report = analyze_fabrication_connectivity(board, output_directory, settings)
    repeated = analyze_fabrication_connectivity(board, output_directory, settings)

    assert report == repeated
    assert report.status == "REVIEW"
    assert report.unsupported_reasons == ()
    assert len(report.findings) == 1
    finding = report.findings[0]
    assert finding.code == "SOURCE_MASK_APERTURE_MISSING"
    assert finding.contacts == ("J2-1",)
    assert finding.missing_layers == ("F.Mask",)
    assert finding.location_mm == (9.0, -10.0)
    assert "fabrication/board-F_Mask.gbr" in report.artifact_sha256

    blocked = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(
            check_raster_phase_stability=False,
            check_solder_mask_aperture_coverage=True,
            mode="block",
        ),
    )
    ignored = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(
            check_raster_phase_stability=False,
            check_solder_mask_aperture_coverage=True,
            mode="block",
            ignores=(
                FabricationConnectivityIgnore(
                    fingerprint=finding.fingerprint,
                    reason="synthetic exact-fingerprint mask-opening control",
                ),
            ),
        ),
    )
    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert ignored.ignored_findings == (finding,)
