"""Source-bound review of axis-aligned rectangular Gerber pad flashes."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_fabrication_copper_geometry import parse_copper_gerber
from kicad_tooling.hwrepo.release_fabrication_copper_review import (
    review_fabrication_copper_connectivity,
)

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review/rectangular-pad"


def _review(fcu: Path | None = None):
    return review_fabrication_copper_connectivity(
        (fcu or _FIXTURES / "board-F_Cu.gbr", _FIXTURES / "board-B_Cu.gbr"),
        _FIXTURES / "board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def test_native_rectangular_pad_flashes_match_the_d356_terminals() -> None:
    report = _review()
    gerber = parse_copper_gerber(_FIXTURES / "board-F_Cu.gbr")

    assert report.status == "MATCHED"
    assert report.scope == "positive_x2_circular_primitives_and_rectangular_pad_flashes"
    assert report.terminal_count == 6
    assert report.region_count == 6
    assert report.findings == ()
    assert len(gerber.regions) == 6
    assert all(region.is_pad_flash and len(region.vertices2) == 4 for region in gerber.regions)
    widths = {
        max(point[0] for point in region.vertices2) - min(point[0] for point in region.vertices2)
        for region in gerber.regions
    }
    heights = {
        max(point[1] for point in region.vertices2) - min(point[1] for point in region.vertices2)
        for region in gerber.regions
    }
    assert widths == {2_400_000}
    assert heights == {1_400_000}


def test_missing_rectangular_pad_flash_is_localized_against_unchanged_d356(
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


@pytest.mark.parametrize(
    "aperture",
    (
        "%ADD10R,1.200000X0.700000X45.0*%",
        "%ADD10R,1.200000X0.700000*%",
    ),
    ids=("rotated-rectangle", "non-pad-conductor-flash"),
)
def test_rotated_and_non_pad_rectangular_apertures_fail_closed(
    tmp_path: Path,
    aperture: str,
) -> None:
    original = (_FIXTURES / "board-F_Cu.gbr").read_text(encoding="ascii")
    if "X45.0" in aperture:
        mutated = original.replace("%ADD10R,1.200000X0.700000*%", aperture, 1)
    else:
        mutated = original.replace(
            "%TA.AperFunction,SMDPad,CuDef*%", "%TA.AperFunction,Conductor*%", 1
        )
    assert mutated != original
    fault = tmp_path / "board-F_Cu.gbr"
    fault.write_text(mutated, encoding="ascii")

    report = _review(fault)

    assert report.status == "REVIEW"
    assert {finding.code for finding in report.findings} == {"UNSUPPORTED_EVIDENCE"}
