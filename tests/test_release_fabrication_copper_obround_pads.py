"""Source-bound review of axis-aligned obround Gerber pad flashes."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_fabrication_copper_apertures import (
    point_within_obround_pad_flash,
)
from kicad_tooling.hwrepo.release_fabrication_copper_geometry import parse_copper_gerber
from kicad_tooling.hwrepo.release_fabrication_copper_obrounds import (
    obround_pad_flash_region,
)
from kicad_tooling.hwrepo.release_fabrication_copper_review import (
    review_fabrication_copper_connectivity,
)

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review/obround-pad"
_D356_TOLERANCE2 = 2_540


def _review(fcu: Path | None = None):
    return review_fabrication_copper_connectivity(
        (fcu or _FIXTURES / "board-F_Cu.gbr", _FIXTURES / "board-B_Cu.gbr"),
        _FIXTURES / "board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def test_native_obround_pad_flashes_match_the_d356_terminals() -> None:
    report = _review()
    gerber = parse_copper_gerber(_FIXTURES / "board-F_Cu.gbr")

    assert report.status == "MATCHED"
    assert report.scope == "positive_x2_circular_primitives_and_obround_pad_flashes"
    assert report.terminal_count == 6
    assert report.region_count == 6
    assert report.findings == ()
    assert len(gerber.regions) == 6
    assert all(
        region.is_pad_flash and region.pad_flash_shape == "obround" for region in gerber.regions
    )
    assert all(50 <= len(region.vertices2) < 100 for region in gerber.regions)
    assert {region.boundary_error2 for region in gerber.regions} == {504}


def test_missing_obround_pad_flash_is_localized_against_unchanged_d356(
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


@pytest.mark.parametrize(("width_nm", "height_nm"), ((1_200_000, 700_000), (700_000, 1_200_000)))
def test_horizontal_and_vertical_obround_caps_bound_expected_points(
    tmp_path: Path,
    width_nm: int,
    height_nm: int,
) -> None:
    region = obround_pad_flash_region(
        width_nm=width_nm,
        height_nm=height_nm,
        layer="F.Cu",
        layer_index=0,
        net="RETURN_A",
        center2=(0, 0),
        path=tmp_path / "synthetic.gbr",
        line_number=1,
    )

    assert (min(p[0] for p in region.vertices2), max(p[0] for p in region.vertices2)) == (
        -width_nm,
        width_nm,
    )
    assert (min(p[1] for p in region.vertices2), max(p[1] for p in region.vertices2)) == (
        -height_nm,
        height_nm,
    )
    assert point_within_obround_pad_flash((0, 0), region, _D356_TOLERANCE2)
    assert not point_within_obround_pad_flash(
        (width_nm - 1, height_nm - 1), region, _D356_TOLERANCE2
    )


@pytest.mark.parametrize(
    ("original_text", "replacement"),
    (
        (
            "%ADD10O,1.200000X0.700000*%",
            "%ADD10O,1.200000X0.700000X45.0*%",
        ),
        ("%TA.AperFunction,SMDPad,CuDef*%", "%TA.AperFunction,Conductor*%"),
    ),
    ids=("rotated-obround", "non-pad-aperture-function"),
)
def test_unsupported_obround_apertures_fail_closed(
    tmp_path: Path,
    original_text: str,
    replacement: str,
) -> None:
    original = (_FIXTURES / "board-F_Cu.gbr").read_text(encoding="ascii")
    mutated = original.replace(original_text, replacement, 1)
    assert mutated != original
    fault = tmp_path / "board-F_Cu.gbr"
    fault.write_text(mutated, encoding="ascii")

    report = _review(fault)

    assert report.status == "REVIEW"
    assert {finding.code for finding in report.findings} == {"UNSUPPORTED_EVIDENCE"}
