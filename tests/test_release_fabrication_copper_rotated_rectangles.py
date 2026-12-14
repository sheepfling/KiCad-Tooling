"""Source-bound review of rotated rectangular Gerber pad flashes."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_fabrication_copper_geometry import parse_copper_gerber
from kicad_tooling.hwrepo.release_fabrication_copper_review import (
    review_fabrication_copper_connectivity,
)

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review/rotated-rect-pad"


def _review(fcu: Path | None = None):
    return review_fabrication_copper_connectivity(
        (fcu or _FIXTURES / "board-F_Cu.gbr", _FIXTURES / "board-B_Cu.gbr"),
        _FIXTURES / "board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def test_rotated_rectangular_pad_macro_matches_d356_with_bounded_geometry() -> None:
    report = _review()
    gerber = parse_copper_gerber(_FIXTURES / "board-F_Cu.gbr")

    assert report.status == "MATCHED"
    assert report.scope == "positive_x2_circular_primitives_and_rectangular_pad_flashes"
    assert report.terminal_count == 6
    assert report.region_count == 6
    assert report.findings == ()
    assert len(gerber.regions) == 6
    rotated = gerber.regions[0]
    assert rotated.is_pad_flash
    assert rotated.pad_flash_shape == "rectangle"
    assert rotated.boundary_error2 == 1
    assert rotated.vertices2 == (
        (9_646_447, -11_343_503),
        (11_343_503, -9_646_447),
        (10_353_553, -8_656_497),
        (8_656_497, -10_353_553),
    )
    assert (
        max(point[0] for point in rotated.vertices2) - min(point[0] for point in rotated.vertices2)
        == 2_687_006
    )


@pytest.mark.parametrize(
    "angle", ("0.000000", "30.000000", "90.000000", "-45.000000", "360.000000")
)
def test_recognized_rotrect_macro_accepts_bounded_angles(tmp_path: Path, angle: str) -> None:
    original = (_FIXTURES / "board-F_Cu.gbr").read_text(encoding="ascii")
    mutated = original.replace("X45.000000*%", f"X{angle}*%", 1)
    assert mutated != original
    copper = tmp_path / "board-F_Cu.gbr"
    copper.write_text(mutated, encoding="ascii")

    report = _review(copper)
    region = parse_copper_gerber(copper).regions[0]

    assert report.status == "MATCHED"
    assert len(region.vertices2) == 4
    assert region.boundary_error2 == 1


def test_missing_rotated_rectangular_pad_flash_is_localized_against_unchanged_d356(
    tmp_path: Path,
) -> None:
    original = (_FIXTURES / "board-F_Cu.gbr").read_text(encoding="ascii")
    mutated, count = re.subn(
        r"(?m)(%TO\.P,J1,1\*%\n%TO\.N,RETURN_A\*%\n)X[^\n]*D03\*\n",
        r"\1",
        original,
        count=1,
    )
    assert count == 1
    fault = tmp_path / "board-F_Cu.gbr"
    fault.write_text(mutated, encoding="ascii")

    report = _review(fault)

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["MISSING_TERMINAL_COPPER"]
    assert report.findings[0].nets == ("RETURN_A",)
    assert report.terminal_count == 6


@pytest.mark.parametrize("mutation", ("unsupported-angle", "changed-macro", "non-pad-function"))
def test_unrecognized_rotated_rectangle_profiles_fail_closed(tmp_path: Path, mutation: str) -> None:
    original = (_FIXTURES / "board-F_Cu.gbr").read_text(encoding="ascii")
    if mutation == "unsupported-angle":
        mutated = original.replace("X45.000000*%", "X361.000000*%", 1)
    elif mutation == "changed-macro":
        mutated = original.replace("21,1,$1,$2,0,0,$3*%", "20,1,$1,$2,0,0,$3*%", 1)
    else:
        mutated = original.replace(
            "%TA.AperFunction,SMDPad,CuDef*%", "%TA.AperFunction,Conductor*%", 1
        )
    assert mutated != original
    fault = tmp_path / "board-F_Cu.gbr"
    fault.write_text(mutated, encoding="ascii")

    report = _review(fault)

    assert report.status == "REVIEW"
    assert "UNSUPPORTED_EVIDENCE" in {finding.code for finding in report.findings}
