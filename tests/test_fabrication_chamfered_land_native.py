"""Exact-version native evidence for chamfered source-pad review coverage."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import parse_gerber
from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import FabricationConnectivitySettings
from tests.fabrication_connectivity_native_support import export_fabrication_outputs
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
_RECTANGULAR_PAD = '(pad "1" smd rect (at 0 0) (size 1.6 1.0)'
_CHAMFERED_PAD = '(pad "1" smd rect (at 0 0) (size 1.6 1.0) (chamfer_ratio 0.25) (chamfer top_left)'


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_chamfered_pad_remains_explicitly_unreviewed(tmp_path: Path, version: str) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    assert source.count(_RECTANGULAR_PAD) == 1
    board.write_text(source.replace(_RECTANGULAR_PAD, _CHAMFERED_PAD, 1), encoding="utf-8")

    export_fabrication_outputs(
        PINNED_NATIVE_KICAD_IMAGES[version],
        tmp_path,
        fixture_directory,
        output_directory,
        board,
        _COPPER_LAYERS,
    )

    layer = parse_gerber(output_directory / "board-F_Cu.gbr", "F.Cu")
    freepoly_flashes = tuple(
        feature
        for feature in layer.features
        if feature.kind == "flash" and feature.aperture is not None and feature.aperture[0] == "FP"
    )

    assert len(freepoly_flashes) == 1
    assert freepoly_flashes[0].points == ((13.0, -10.0),)
    assert freepoly_flashes[0].aperture is not None
    shape, vertices = freepoly_flashes[0].aperture
    assert shape == "FP"
    assert len(vertices) == 36
    assert vertices[:4] == (-0.8, 0.25, -0.55, 0.5)
    assert vertices[:2] == vertices[-2:]
    xs, ys = vertices[::2], vertices[1::2]
    assert (min(xs), max(xs), min(ys), max(ys)) == (-0.8, 0.8, -0.5, 0.5)

    report = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )
    repeated = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )

    assert report == repeated
    assert report.status == "REVIEW"
    assert report.unsupported_reasons == ()
    assert {finding.code for finding in report.findings} == {"SOURCE_LAND_GEOMETRY_UNREVIEWED"}
    finding = report.findings[0]
    assert finding.contacts == ("J3-1",)
    assert finding.land_coverage_evidence is not None
    assert finding.land_coverage_evidence.reason == "unsupported_chamfered_pad"
