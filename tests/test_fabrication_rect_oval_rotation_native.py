"""Exact-version Gerber evidence for arbitrary rectangle and oval rotations."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from kicad_tooling.hwrepo.fabrication_artwork import parse_gerber
from kicad_tooling.hwrepo.fabrication_contact_land import (
    missing_source_land_flashes,
    source_land_assessment,
)
from kicad_tooling.hwrepo.fabrication_contact_source import source_component_pads
from tests.fabrication_connectivity_native_support import (
    remove_native_gerber_flash,
    run_kicad_cli,
)
from tests.native_kicad_support import execute_kicad_cli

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
    "fixtures/fabrication-connectivity/multilayer/four-layer-shaped-land-flash.kicad_pcb"
)
_CASES = (
    pytest.param("rect", 1, 0, id="rect-0_001-degree"),
    pytest.param("rect", 17_600, 0, id="rect-17_6-degrees"),
    pytest.param("rect", 89_999, 0, id="rect-before-quarter-turn"),
    pytest.param("rect", 90_000, 0, id="rect-quarter-turn"),
    pytest.param("rect", 90_001, 0, id="rect-after-quarter-turn"),
    pytest.param("rect", 359_999, 0, id="rect-before-full-turn"),
    pytest.param("rect", 17_600, 52_500, id="rect-pad-angle-with-footprint-rotation"),
    pytest.param("rect", 0, 52_500, id="rect-footprint-rotation-only"),
    pytest.param("oval", 1, 0, id="oval-0_001-degree"),
    pytest.param("oval", 17_600, 0, id="oval-17_6-degrees"),
    pytest.param("oval", 89_999, 0, id="oval-before-quarter-turn"),
    pytest.param("oval", 90_000, 0, id="oval-quarter-turn"),
    pytest.param("oval", 90_001, 0, id="oval-after-quarter-turn"),
    pytest.param("oval", 359_999, 0, id="oval-before-full-turn"),
    pytest.param("oval", 17_600, 52_500, id="oval-pad-angle-with-footprint-rotation"),
    pytest.param("oval", 0, 52_500, id="oval-footprint-rotation-only"),
)


def _degrees(millidegrees: int) -> str:
    return f"{millidegrees / 1000:.3f}".rstrip("0").rstrip(".") or "0"


def _board_with_rotated_land(shape: str, pad_angle: int, footprint_angle_mdeg: int) -> str:
    source = _FIXTURE.read_text(encoding="utf-8")
    footprint = '(footprint "Synthetic:TwoPadConnector" (layer "F.Cu") (at 5 5)'
    assert source.count(footprint) == 1
    source = source.replace(
        footprint,
        footprint[:-1] + f" {_degrees(footprint_angle_mdeg)})",
        1,
    )
    target = '(pad "2" thru_hole rect (at 4 0) (size 1.6 1.0)'
    assert source.count(target) == 1
    source = source.replace(
        target,
        f'(pad "2" thru_hole {shape} (at 4 0 {_degrees(pad_angle)}) (size 1.6 1.0)',
        1,
    )
    for pad in (
        '(pad "1" thru_hole oval (at 0 0 90) (size 1.6 1.0)',
        '(pad "3" thru_hole rect (at 8 0 90) (size 1.6 1.0)',
    ):
        assert source.count(pad) == 1
        circle = (
            pad.replace("oval", "circle", 1)
            .replace("rect", "circle", 1)
            .replace("(size 1.6 1.0)", "(size 1.2 1.2)", 1)
        )
        source = source.replace(pad, circle, 1)
    return source


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
def test_native_kicad_image_matches_declared_rotation_profile(
    tmp_path: Path, version: str, image: str
) -> None:
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    output_directory = tmp_path / "output"
    output_directory.mkdir()

    result = execute_kicad_cli(
        image,
        ("kicad-cli", "version"),
        tmp_path,
        home_directory="fabrication-rect-oval-native-version",
        fixture_directory=fixture_directory,
        output_directory=output_directory,
    )

    assert result.returncode == 0
    assert result.stdout.strip() == version
    assert result.error is None


@pytest.mark.parametrize(("version", "image"), KICAD_10_NATIVE_TOOLCHAINS)
@pytest.mark.parametrize(("shape", "pad_angle", "footprint_angle"), _CASES)
def test_native_rotated_rect_and_oval_flashes_match_source_and_detect_missing_contact(
    tmp_path: Path,
    version: str,
    image: str,
    shape: str,
    pad_angle: int,
    footprint_angle: int,
) -> None:
    source = _board_with_rotated_land(shape, pad_angle, footprint_angle)
    fixture_directory = tmp_path / "fixtures"
    fixture_directory.mkdir()
    board = fixture_directory / "board.kicad_pcb"
    board.write_text(source, encoding="utf-8")
    first_output = tmp_path / "first"
    second_output = tmp_path / "second"
    first_output.mkdir()
    second_output.mkdir()
    arguments = (
        "pcb",
        "export",
        "gerbers",
        "--layers",
        "F.Cu",
        "--no-protel-ext",
        "--check-zones",
        "--output",
    )
    run_kicad_cli(
        image, tmp_path, fixture_directory, first_output, board, (*arguments, str(first_output))
    )
    run_kicad_cli(
        image, tmp_path, fixture_directory, second_output, board, (*arguments, str(second_output))
    )

    first_gerber = first_output / "board-F_Cu.gbr"
    second_gerber = second_output / "board-F_Cu.gbr"
    first_text = first_gerber.read_text(encoding="utf-8")
    layer = parse_gerber(first_gerber, "F.Cu")
    assert layer == parse_gerber(second_gerber, "F.Cu")
    assessment = source_land_assessment(source_component_pads(source), ())
    assert assessment.unreviewed == ()
    assert missing_source_land_flashes((layer,), assessment.requirements) == ()

    target = next(
        requirement for requirement in assessment.requirements if requirement.contact == "J1-2"
    )
    fault_text = remove_native_gerber_flash(
        first_text,
        target.x_nm / 1_000_000,
        -target.y_nm / 1_000_000,
    )
    first_gerber.write_text(fault_text, encoding="utf-8")
    fault_layer = parse_gerber(first_gerber, "F.Cu")
    missing = missing_source_land_flashes((fault_layer,), assessment.requirements)
    assert len(missing) == 1
    assert missing[0].requirement.contact == "J1-2"
    assert missing[0].layers == ("F.Cu",)
