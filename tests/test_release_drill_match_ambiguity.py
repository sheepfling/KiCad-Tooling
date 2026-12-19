"""Nearby fabrication drill hits must not acquire arbitrary diameter matches."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_drill_match_ambiguity import ambiguous_drill_diameters
from kicad_tooling.hwrepo.release_fabrication_drill_review import review_plated_drill_locations

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(
    ("expected", "hits", "ambiguous"),
    [
        ({(0, 0): 300, (20, 0): 400}, {(0, 0): (300, 1), (20, 0): (400, 1)}, False),
        ({(0, 0): 300, (2, 0): 400}, {(0, 0): (300, 1), (2, 0): (400, 1)}, True),
        ({(0, 0): 300, (2, 0): 400}, {(1, 0): (300, 1)}, True),
        ({(0, 0): 300}, {(0, 0): (300, 1), (2, 0): (400, 1)}, True),
        ({(0, 0): 300, (2, 0): 300}, {(1, 0): (300, 1)}, False),
    ],
)
def test_nearby_diameter_evidence(
    expected: dict[tuple[int, int], int],
    hits: dict[tuple[int, int], tuple[int, int]],
    ambiguous: bool,
) -> None:
    assert ambiguous_drill_diameters(expected, hits, 5) is ambiguous


def test_ambiguous_native_coordinate_candidates_do_not_match(tmp_path: Path) -> None:
    fixtures = Path(__file__).parent / "fixtures/fabrication-drill-review"
    d356 = tmp_path / "nearby.d356"
    original = (fixtures / "board.d356").read_text(encoding="ascii")
    extra = "317RETURN           VIA        MD0218PA00X+003938Y-001969X0315Y0000R000S3\n"
    d356.write_text(original.replace("999\n", extra + "999\n"), encoding="ascii")
    drill = tmp_path / "nearby-PTH.drl"
    original_drill = (fixtures / "board-PTH.drl").read_text(encoding="ascii")
    drill.write_text(
        original_drill.replace("M30\n", "T2C0.500\nX10.002Y-5.0\nM30\n")
        .replace("%\n", "T2C0.500\n%\n", 1)
        .replace("T2C0.500\nX", "T2\nX"),
        encoding="ascii",
    )
    report = review_plated_drill_locations(
        d356,
        (drill, fixtures / "board-NPTH.drl"),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "ambiguous diameter" in report.findings[0].message
