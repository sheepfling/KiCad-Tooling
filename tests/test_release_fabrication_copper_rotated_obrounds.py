"""Source-bound review of KiCad's exact rotated-obround Gerber macro."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_fabrication_copper_geometry import parse_copper_gerber
from kicad_tooling.hwrepo.release_fabrication_copper_regions import point_in_region
from kicad_tooling.hwrepo.release_fabrication_copper_review import (
    review_fabrication_copper_connectivity,
)

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review/rotated-obround-pad"


def _review(fcu: Path | None = None):
    return review_fabrication_copper_connectivity(
        (fcu or _FIXTURES / "board-F_Cu.gbr", _FIXTURES / "board-B_Cu.gbr"),
        _FIXTURES / "board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def test_rotated_obround_macro_matches_native_d356_terminals() -> None:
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
    rotated_pad = gerber.regions[0]
    assert 50 <= len(rotated_pad.vertices2) < 100
    assert rotated_pad.boundary_error2 == 506
    assert point_in_region((10_000_000, -10_000_000), rotated_pad) is True


def test_missing_rotated_obround_flash_is_localized_against_unchanged_d356(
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
    ("original_text", "replacement"),
    (
        (
            "20,1,$1,$2,$3,$4,$5,0*",
            "20,1,$1,$2,$3,$4,$5,1*",
        ),
        (
            "%TA.AperFunction,SMDPad,CuDef*%",
            "%TA.AperFunction,Conductor*%",
        ),
        (
            "%ADD10HorizOval,0.700000X0.176777X0.176777X-0.176777X-0.176777X0*%",
            "%ADD10HorizOval,0.700000X0.176777X0.176777X-0.176777X-0.176777X45*%",
        ),
        (
            "%ADD10HorizOval,0.700000X0.176777X0.176777X-0.176777X-0.176777X0*%",
            "%ADD10HorizOval,0.700000X0.176777X0.176777X-0.176774X-0.176777X0*%",
        ),
        (
            "%ADD10HorizOval,0.700000X0.176777X0.176777X-0.176777X-0.176777X0*%",
            "%ADD10HorizOval,0.700000X0.176777X0.176777X0.176777X0.176777X0*%",
        ),
        (
            "%ADD10HorizOval,0.700000X0.176777X0.176777X-0.176777X-0.176777X0*%",
            "%ADD10HorizOval,0.700000X0.176777X0.176777X-0.176777X-0.176777*%",
        ),
    ),
    ids=(
        "changed-macro-recipe",
        "non-pad-function",
        "nonzero-macro-angle",
        "asymmetric-cap-centers",
        "coincident-cap-centers",
        "wrong-parameter-count",
    ),
)
def test_out_of_profile_rotated_obround_evidence_fails_closed(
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
