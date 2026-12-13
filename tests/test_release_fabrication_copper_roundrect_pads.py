"""Source-bound review of supported rounded-rectangle Gerber pad flashes."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.release_fabrication_copper_geometry import parse_copper_gerber
from kicad_tooling.hwrepo.release_fabrication_copper_models import FabricationCopperReview
from kicad_tooling.hwrepo.release_fabrication_copper_regions import CopperRegion
from kicad_tooling.hwrepo.release_fabrication_copper_review import (
    review_fabrication_copper_connectivity,
)
from kicad_tooling.hwrepo.release_fabrication_copper_scope import fabrication_copper_scope

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review/roundrect-pad"
PadShape = Literal["rectangle", "obround", "roundrect"]


def _review(fcu: Path | None = None):
    return review_fabrication_copper_connectivity(
        (fcu or _FIXTURES / "board-F_Cu.gbr", _FIXTURES / "board-B_Cu.gbr"),
        _FIXTURES / "board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def test_native_rounded_rectangle_pad_flashes_match_the_d356_terminals() -> None:
    report = _review()
    gerber = parse_copper_gerber(_FIXTURES / "board-F_Cu.gbr")

    assert report.status == "MATCHED"
    assert report.scope == "positive_x2_circular_primitives_and_roundrect_pad_flashes"
    assert report.terminal_count == 6
    assert report.region_count == 6
    assert report.findings == ()
    assert len(gerber.regions) == 6
    assert all(
        region.is_pad_flash and region.pad_flash_shape == "roundrect" for region in gerber.regions
    )
    assert all(50 <= len(region.vertices2) < 100 for region in gerber.regions)
    assert {region.boundary_error2 for region in gerber.regions} == {504}
    rotated = gerber.regions[0]
    xs = [point[0] for point in rotated.vertices2]
    ys = [point[1] for point in rotated.vertices2]
    assert max(xs) - min(xs) == max(ys) - min(ys) == 2_455_048


@pytest.mark.parametrize(
    ("shapes", "bounded", "expected"),
    (
        (("roundrect",), False, "positive_x2_circular_primitives_and_roundrect_pad_flashes"),
        (
            ("rectangle", "roundrect"),
            True,
            (
                "positive_x2_circular_primitives_and_rectangular_and_roundrect_pad_flashes_"
                "and_bounded_regions"
            ),
        ),
        (
            ("obround", "roundrect"),
            False,
            "positive_x2_circular_primitives_and_obround_and_roundrect_pad_flashes",
        ),
        (
            ("rectangle", "obround", "roundrect"),
            True,
            (
                "positive_x2_circular_primitives_and_rectangular_and_obround_and_roundrect_"
                "pad_flashes_and_bounded_regions"
            ),
        ),
    ),
)
def test_roundrect_scope_names_mixed_supported_profiles(
    shapes: tuple[PadShape, ...], bounded: bool, expected: str
) -> None:
    regions = tuple(
        CopperRegion("F.Cu", 0, "RETURN", (), is_pad_flash=True, pad_flash_shape=shape)
        for shape in shapes
    )
    if bounded:
        regions = (*regions, CopperRegion("F.Cu", 0, "RETURN", ((0, 0),)))

    scope = fabrication_copper_scope(regions)
    report = FabricationCopperReview(
        status="MATCHED",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        scope=scope,
        layer_names=("F.Cu",),
    )

    assert report.scope == expected


def test_missing_rounded_rectangle_flash_is_localized_against_unchanged_d356(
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
    "mutation", ("rotate", "skew-corners", "change-macro-recipe", "non-pad-function")
)
def test_unsupported_rounded_rectangle_macro_profiles_fail_closed(
    tmp_path: Path, mutation: str
) -> None:
    original = (_FIXTURES / "board-F_Cu.gbr").read_text(encoding="ascii")
    if mutation == "rotate":
        mutated = original.replace("X0*%\n%TD*%", "X45*%\n%TD*%", 1)
    elif mutation == "skew-corners":
        mutated = original.replace("X0.473762X0.176777X", "X0.473772X0.176777X", 1)
    elif mutation == "non-pad-function":
        mutated = original.replace(
            "%TA.AperFunction,SMDPad,CuDef*%", "%TA.AperFunction,Conductor*%", 1
        )
    else:
        mutated = original.replace(
            "4,1,4,$2,$3,$4,$5,$6,$7,$8,$9,$2,$3,0*",
            "4,1,4,$2,$3,$4,$5,$6,$7,$8,$9,$2,$3,45*",
            1,
        )
    assert mutated != original
    fault = tmp_path / "board-F_Cu.gbr"
    fault.write_text(mutated, encoding="ascii")

    report = _review(fault)

    assert report.status == "REVIEW"
    assert "UNSUPPORTED_EVIDENCE" in {finding.code for finding in report.findings}
