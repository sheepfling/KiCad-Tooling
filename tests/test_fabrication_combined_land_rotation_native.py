"""Exact-version Gerber evidence for combined pad and footprint rotations."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import parse_gerber
from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import FabricationConnectivitySettings
from tests.fabrication_connectivity_native_support import (
    export_fabrication_outputs,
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
    "fixtures/fabrication-connectivity/multilayer/four-layer-shaped-land-flash.kicad_pcb"
)
_LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
@pytest.mark.parametrize(
    ("number", "shape", "old_pad", "other_pad", "target_y"),
    (
        (
            "1",
            "O",
            '(pad "1" thru_hole oval (at 0 0 90)',
            '(pad "3" thru_hole rect (at 8 0 90)',
            15,
        ),
        (
            "3",
            "R",
            '(pad "3" thru_hole rect (at 8 0 90)',
            '(pad "1" thru_hole oval (at 0 0 90)',
            7,
        ),
    ),
)
def test_combined_rotation_support_is_limited_to_native_verified_shapes(
    tmp_path: Path,
    version: str,
    number: str,
    shape: str,
    old_pad: str,
    other_pad: str,
    target_y: int,
) -> None:
    board_text = _FIXTURE.read_text(encoding="utf-8")
    old_footprint = '(footprint "Synthetic:TwoPadConnector" (layer "F.Cu") (at 5 5)'
    assert board_text.count(old_footprint) == 1
    rotated_footprint = old_footprint.replace("(at 5 5)", "(at 5 15 90)")
    board_text = board_text.replace(old_footprint, rotated_footprint, 1)
    assert board_text.count(old_pad) == 1
    board_text = board_text.replace(old_pad, old_pad[:-3] + "45)", 1)
    for selector in ('(pad "2" thru_hole rect (at 4 0)', other_pad):
        line = next(item for item in board_text.splitlines() if selector in item)
        circle_line = line.replace("rect", "circle", 1).replace("oval", "circle", 1)
        circle_line = circle_line.replace("(size 1.6 1.0)", "(size 1.6 1.6)", 1)
        board_text = board_text.replace(line, circle_line, 1)
    original_route = "(start 5 5) (end 13 5)"
    assert board_text.count(original_route) == 2
    board_text = board_text.replace(original_route, "(start 5 15) (end 5 7)")
    insertion = "\n  (gr_line"
    assert board_text.count(insertion) >= 1
    surface_route = (
        f"\n  (segment (start 4.5 {target_y}) (end 5.5 {target_y}) "
        '(width 0.3) (layer "F.Cu") (net 1) '
        '(uuid "00000000-0000-0000-0000-000000000104"))'
    )
    board_text = board_text.replace(insertion, surface_route + insertion, 1)

    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    board.write_text(board_text, encoding="utf-8")
    export_fabrication_outputs(
        PINNED_NATIVE_KICAD_IMAGES[version],
        tmp_path,
        fixture_directory,
        output_directory,
        board,
        _LAYERS,
    )
    copper = parse_gerber(output_directory / "board-F_Cu.gbr", "F.Cu")
    target_flashes = tuple(
        feature
        for feature in copper.features
        if feature.kind == "flash"
        and feature.aperture is not None
        and feature.aperture[0] == shape
        and feature.points == ((5.0, float(-target_y)),)
    )
    control = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )
    assert len(target_flashes) == 1
    assert target_flashes[0].aperture is not None
    if shape == "R":
        assert control.status == "REVIEW"
        geometry_findings = tuple(
            item for item in control.findings if item.code == "SOURCE_LAND_GEOMETRY_UNREVIEWED"
        )
        assert len(geometry_findings) == 1
        assert geometry_findings[0].contacts == (f"J1-{number}",)
        assert geometry_findings[0].land_coverage_evidence is not None
        assert geometry_findings[0].land_coverage_evidence.reason == "unsupported_rotation"
        assert not any(item.code == "SOURCE_LAND_FLASH_MISSING" for item in control.findings)
        return

    assert control.status == "PASS"
    assert control.findings == ()
    assert control.unsupported_reasons == ()
    assert len(target_flashes[0].aperture[1]) == 3
    assert target_flashes[0].aperture[1][2] == pytest.approx(45.0)

    copper_gerber = output_directory / "board-F_Cu.gbr"
    original = copper_gerber.read_text(encoding="utf-8")
    copper_gerber.write_text(remove_native_gerber_flash(original, 5, target_y), encoding="utf-8")
    fault = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )
    repeated = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )
    assert fault == repeated
    findings = tuple(item for item in fault.findings if item.code == "SOURCE_LAND_FLASH_MISSING")
    assert fault.status == "REVIEW"
    assert fault.unsupported_reasons == ()
    assert len(findings) == 1
    assert findings[0].contacts == (f"J1-{number}",)
    assert findings[0].missing_layers == ("F.Cu",)
