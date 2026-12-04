"""Exact-version native evidence for chamfered source-pad review coverage."""

from __future__ import annotations

import os
from itertools import pairwise
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_artwork import parse_gerber
from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivityIgnore,
    FabricationConnectivitySettings,
)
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
    "fixtures/fabrication-connectivity/multilayer/four-layer-smd-land-flash.kicad_pcb"
)
_COPPER_LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
_RECTANGULAR_PAD = '(pad "1" smd rect (at 0 0) (size 1.6 1.0)'
_CHAMFERED_PAD = '(pad "1" smd rect (at 0 0) (size 1.6 1.0) (chamfer_ratio 0.25) (chamfer {corner})'


def _source_for_side(source: str, side: str) -> tuple[str, str]:
    if side == "top":
        return source, "F.Cu"
    assert side == "bottom"
    top_footprint = '(footprint "Synthetic:TopRectangle" (layer "F.Cu")'
    bottom_footprint = '(footprint "Synthetic:TopRectangle" (layer "B.Cu")'
    assert source.count(top_footprint) == 1
    source = source.replace(top_footprint, bottom_footprint, 1)
    front_layers = f'{_RECTANGULAR_PAD} (layers "F.Cu" "F.Paste" "F.Mask")'
    back_layers = '(layers "B.Cu" "B.Paste" "B.Mask")'
    assert source.count(front_layers) == 1
    return source.replace(front_layers, f"{_RECTANGULAR_PAD} {back_layers}", 1), "B.Cu"


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
@pytest.mark.parametrize("side", ("top", "bottom"))
@pytest.mark.parametrize("corner", ("top_left", "top_right", "bottom_left", "bottom_right"))
def test_native_chamfered_pad_signature_and_missing_flash(
    tmp_path: Path, version: str, side: str, corner: str
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    assert source.count(_RECTANGULAR_PAD) == 1
    source, expected_layer = _source_for_side(source, side)
    board.write_text(
        source.replace(_RECTANGULAR_PAD, _CHAMFERED_PAD.format(corner=corner), 1),
        encoding="utf-8",
    )

    export_fabrication_outputs(
        PINNED_NATIVE_KICAD_IMAGES[version],
        tmp_path,
        fixture_directory,
        output_directory,
        board,
        _COPPER_LAYERS,
    )

    layer = parse_gerber(
        output_directory / f"board-{expected_layer.replace('.', '_')}.gbr", expected_layer
    )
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
    assert vertices[:2] == vertices[-2:]
    xs, ys = vertices[::2], vertices[1::2]
    assert (min(xs), max(xs), min(ys), max(ys)) == (-0.8, 0.8, -0.5, 0.5)
    expected_segment = {
        "top_left": ((-0.8, 0.25), (-0.55, 0.5)),
        "top_right": ((0.55, 0.5), (0.8, 0.25)),
        "bottom_left": ((-0.8, -0.25), (-0.55, -0.5)),
        "bottom_right": ((0.8, -0.25), (0.55, -0.5)),
    }[corner]
    points = tuple(zip(vertices[::2], vertices[1::2], strict=True))
    assert any(
        (left == expected_segment[0] and right == expected_segment[1])
        or (left == expected_segment[1] and right == expected_segment[0])
        for left, right in pairwise(points)
    )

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
    assert report.status == "PASS"
    assert report.unsupported_reasons == ()
    assert report.findings == ()

    gerber_path = output_directory / f"board-{expected_layer.replace('.', '_')}.gbr"
    original = gerber_path.read_text(encoding="utf-8")
    gerber_path.write_text(_perturb_native_round_corner_vertex(original), encoding="utf-8")
    mismatched = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )
    assert mismatched.status == "REVIEW"
    assert mismatched.unsupported_reasons == ()
    assert len(mismatched.findings) == 1
    geometry_review = mismatched.findings[0]
    assert geometry_review.code == "SOURCE_LAND_GEOMETRY_UNREVIEWED"
    assert geometry_review.contacts == ("J3-1",)
    assert geometry_review.land_coverage_evidence is not None
    assert geometry_review.land_coverage_evidence.reason == "chamfered_outline_mismatch"

    gerber_path.write_text(remove_native_gerber_flash(original, 13, 10), encoding="utf-8")
    fault = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )
    repeated_fault = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )

    assert fault == repeated_fault
    assert fault.status == "REVIEW"
    assert fault.unsupported_reasons == ()
    assert {item.code for item in fault.findings} == {
        "SOURCE_LAND_FLASH_MISSING",
        "SOURCE_LAND_GEOMETRY_UNREVIEWED",
    }
    missing = next(item for item in fault.findings if item.code == "SOURCE_LAND_FLASH_MISSING")
    assert missing.contacts == ("J3-1",)
    assert missing.location_mm == (13.0, -10.0)
    assert missing.missing_layers == (expected_layer,)

    blocked = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(mode="block", check_raster_phase_stability=False),
    )
    ignored = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(
            mode="block",
            check_raster_phase_stability=False,
            ignores=tuple(
                FabricationConnectivityIgnore(
                    fingerprint=item.fingerprint,
                    reason="synthetic exact-fingerprint chamfer review control",
                )
                for item in fault.findings
            ),
        ),
    )
    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert ignored.ignored_findings == fault.findings

    gerber_path.write_text(original, encoding="utf-8")
    restored = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )
    assert restored == report


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
@pytest.mark.parametrize("side", ("top", "bottom"))
def test_native_four_corner_outline_matches_and_changed_outline_is_reviewed(
    tmp_path: Path, version: str, side: str
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    assert source.count(_RECTANGULAR_PAD) == 1
    source, expected_layer = _source_for_side(source, side)
    board.write_text(
        source.replace(
            _RECTANGULAR_PAD,
            _CHAMFERED_PAD.format(corner="top_left top_right bottom_left bottom_right"),
            1,
        ),
        encoding="utf-8",
    )
    export_fabrication_outputs(
        PINNED_NATIVE_KICAD_IMAGES[version],
        tmp_path,
        fixture_directory,
        output_directory,
        board,
        _COPPER_LAYERS,
    )

    report = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )

    assert report.status == "PASS"
    assert report.unsupported_reasons == ()
    assert report.findings == ()

    gerber_path = output_directory / f"board-{expected_layer.replace('.', '_')}.gbr"
    original = gerber_path.read_text(encoding="utf-8")
    gerber_path.write_text(_perturb_native_outline8p_aperture(original), encoding="utf-8")
    mismatched = analyze_fabrication_connectivity(
        board,
        output_directory,
        FabricationConnectivitySettings(check_raster_phase_stability=False),
    )
    assert mismatched.status == "REVIEW"
    assert mismatched.unsupported_reasons == ()
    assert len(mismatched.findings) == 1
    finding = mismatched.findings[0]
    assert finding.code == "SOURCE_LAND_GEOMETRY_UNREVIEWED"
    assert finding.contacts == ("J3-1",)
    assert finding.land_coverage_evidence is not None
    assert finding.land_coverage_evidence.reason == "chamfered_outline_mismatch"


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
@pytest.mark.parametrize("side", ("top", "bottom"))
@pytest.mark.parametrize(
    ("footprint_rotation", "pad_rotation", "corners"),
    (
        pytest.param(0, 45, "top_left", id="rotated-freepoly"),
        pytest.param(
            0,
            45,
            "top_left top_right bottom_left bottom_right",
            id="rotated-outline8p",
        ),
        pytest.param(0, 90, "top_left", id="quarter-turn-freepoly"),
        pytest.param(
            0,
            90,
            "top_left top_right bottom_left bottom_right",
            id="quarter-turn-outline8p",
        ),
        pytest.param(45, 0, "top_left", id="footprint-rotation-only"),
        pytest.param(180, 0, "top_left", id="footprint-half-turn-only"),
    ),
)
def test_native_rotated_chamfered_pads_match_and_review_changed_outlines(
    tmp_path: Path,
    version: str,
    side: str,
    footprint_rotation: int,
    pad_rotation: int,
    corners: str,
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    source = _FIXTURE.read_text(encoding="utf-8")
    source, expected_layer = _source_for_side(source, side)
    placement = "(at 13 10)"
    assert source.count(placement) == 1
    source = source.replace(placement, f"(at 13 10 {footprint_rotation})", 1)
    pad = _CHAMFERED_PAD.format(corner=corners)
    if pad_rotation:
        pad = pad.replace("(at 0 0)", f"(at 0 0 {pad_rotation})", 1)
    assert source.count(_RECTANGULAR_PAD) == 1
    board.write_text(source.replace(_RECTANGULAR_PAD, pad, 1), encoding="utf-8")
    export_fabrication_outputs(
        PINNED_NATIVE_KICAD_IMAGES[version],
        tmp_path,
        fixture_directory,
        output_directory,
        board,
        _COPPER_LAYERS,
    )

    settings = FabricationConnectivitySettings(check_raster_phase_stability=False)
    report = analyze_fabrication_connectivity(board, output_directory, settings)

    assert report.status == "PASS"
    assert report.unsupported_reasons == ()
    assert report.findings == ()

    gerber_path = output_directory / f"board-{expected_layer.replace('.', '_')}.gbr"
    original = gerber_path.read_text(encoding="utf-8")
    perturb = (
        _perturb_native_outline8p_aperture
        if len(corners.split()) == 4
        else _perturb_native_round_corner_vertex
    )
    gerber_path.write_text(perturb(original), encoding="utf-8")
    mismatched = analyze_fabrication_connectivity(board, output_directory, settings)

    assert mismatched.status == "REVIEW"
    assert mismatched.unsupported_reasons == ()
    assert len(mismatched.findings) == 1
    finding = mismatched.findings[0]
    assert finding.code == "SOURCE_LAND_GEOMETRY_UNREVIEWED"
    assert finding.contacts == ("J3-1",)
    assert finding.land_coverage_evidence is not None
    assert finding.land_coverage_evidence.reason == "chamfered_outline_mismatch"


def _perturb_native_round_corner_vertex(text: str) -> str:
    """Change one native arc vertex while preserving the pad center and chamfer edges."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not line.startswith("4,1,"):
            continue
        fields = line.split(",")
        coordinates = fields[3:-1]
        for offset in range(0, len(coordinates) - 2, 2):
            x, y = float(coordinates[offset]), float(coordinates[offset + 1])
            if abs(x) < 0.8 and abs(y) < 0.5:
                coordinates[offset] = f"{x + 0.005:.6f}"
                fields[3:-1] = coordinates
                lines[index] = ",".join(fields)
                return "\n".join(lines) + "\n"
        raise AssertionError("native FreePoly macro has no rounded-corner interior point")
    raise AssertionError("native copper Gerber has no FreePoly macro")


def _perturb_native_outline8p_aperture(text: str) -> str:
    """Change one bounded Outline8P vertex while retaining its center and bounds."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not line.startswith("%ADD") or "Outline8P," not in line:
            continue
        prefix, raw_values = line.split(",", 1)
        suffix = "*%"
        if not raw_values.endswith(suffix):
            raise AssertionError("native Outline8P aperture has no terminator")
        values = raw_values[: -len(suffix)].split("X")
        if len(values) != 17:
            raise AssertionError("native Outline8P aperture has unexpected parameter count")
        values[2] = f"{float(values[2]) + 0.005:.6f}"
        lines[index] = f"{prefix},{'X'.join(values)}{suffix}"
        return "\n".join(lines) + "\n"
    raise AssertionError("native copper Gerber has no Outline8P aperture")
