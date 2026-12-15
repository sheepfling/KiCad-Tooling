"""Synthetic fault and control coverage for Gerber multi-contour regions."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_fabrication_copper_multi_contour import remove_second_contour
from kicad_tooling.hwrepo.release_fabrication_copper_geometry import parse_copper_gerber
from kicad_tooling.hwrepo.release_fabrication_copper_review import (
    review_fabrication_copper_connectivity,
)

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review/multiple-contours"


def _review(fcu: Path | None = None):
    return review_fabrication_copper_connectivity(
        (fcu or _FIXTURES / "board-F_Cu.gbr", _FIXTURES / "board-B_Cu.gbr"),
        _FIXTURES / "board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def test_overlapping_contours_in_one_gerber_region_match_two_d356_terminals() -> None:
    gerber = parse_copper_gerber(_FIXTURES / "board-F_Cu.gbr")
    report = _review()

    assert len(gerber.regions) == 2
    assert all(len(region.vertices2) == 4 for region in gerber.regions)
    assert report.status == "MATCHED"
    assert report.scope == "positive_x2_circular_primitives_and_linear_regions"
    assert report.terminal_count == 2
    assert report.region_count == 2
    assert report.findings == ()


def test_missing_second_contour_is_reported_against_unchanged_d356(tmp_path: Path) -> None:
    original = (_FIXTURES / "board-F_Cu.gbr").read_bytes()
    fault = tmp_path / "missing-contour-F_Cu.gbr"
    fault.write_bytes(remove_second_contour(original))

    report = _review(fault)

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["OPEN_NET_COMPONENTS"]
    assert report.terminal_count == 2


def test_separated_contours_remain_disconnected_same_net_components(tmp_path: Path) -> None:
    original = (_FIXTURES / "board-F_Cu.gbr").read_text(encoding="ascii")
    replacements = (
        ("X12000000Y0D01*", "X6000000Y0D01*"),
        ("X12000000Y-10000000D01*", "X6000000Y-10000000D01*"),
        ("X8000000Y0D02*", "X14000000Y0D02*"),
        ("X8000000Y-10000000D01*", "X14000000Y-10000000D01*"),
        ("X8000000Y0D01*", "X14000000Y0D01*"),
    )
    mutated = original
    for expected, replacement in replacements:
        assert mutated.count(expected) == 1
        mutated = mutated.replace(expected, replacement, 1)
    disjoint = tmp_path / "disjoint-contours-F_Cu.gbr"
    disjoint.write_text(mutated, encoding="ascii")

    report = _review(disjoint)

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["OPEN_NET_COMPONENTS"]
    assert report.region_count == 2


def test_open_contour_before_next_d02_fails_closed(tmp_path: Path) -> None:
    original = (_FIXTURES / "board-F_Cu.gbr").read_text(encoding="ascii")
    mutated, count = re.subn(
        r"(?m)^X0Y0D01\*$",
        "X1000000Y0D01*",
        original,
        count=1,
    )
    assert count == 1
    fault = tmp_path / "open-first-contour-F_Cu.gbr"
    fault.write_text(mutated, encoding="ascii")

    report = _review(fault)

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "does not close explicitly" in report.findings[0].message


def test_curved_contour_error_is_scoped_to_its_contour(tmp_path: Path) -> None:
    zone = Path(__file__).parent / "fixtures/fabrication-copper-review/zone"
    original = (zone / "board-F_Cu.gbr").read_text(encoding="ascii")
    straight_edges = "G01*\nX19988614Y-73658D01*\nX20000000Y-126000D01*\n"
    curved_edges = "G75*\nG02*\nX20000000Y-126000I-68121J-105998D01*\nG01*\n"
    assert original.count(straight_edges) == 1
    mutated = original.replace(straight_edges, curved_edges, 1)
    second_contour = (
        "X8000000Y-4000000D02*\n"
        "X12000000Y-4000000D01*\n"
        "X12000000Y-6000000D01*\n"
        "X8000000Y-6000000D01*\n"
        "X8000000Y-4000000D01*\n"
    )
    assert mutated.count("G37*\n") == 1
    mutated = mutated.replace("G37*\n", second_contour + "G37*\n", 1)
    fcu = tmp_path / "curved-multiple-contours-F_Cu.gbr"
    fcu.write_text(mutated, encoding="ascii")

    parsed = parse_copper_gerber(fcu)
    report = review_fabrication_copper_connectivity(
        (fcu, zone / "board-B_Cu.gbr"),
        zone / "board.d356",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )

    assert len(parsed.regions) == 2
    assert parsed.regions[0].boundary_error2 == 24
    assert parsed.regions[1].boundary_error2 == 0
    assert report.status == "MATCHED"
    assert report.scope == "positive_x2_circular_primitives_and_bounded_arc_regions"
