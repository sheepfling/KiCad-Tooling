"""Review collinear wire overlaps and ordinary joins."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from kicad_tooling.hwrepo.schematic_geometry_types import WireSegment
from kicad_tooling.hwrepo.schematic_wire_overlaps import overlapping_wire_segments
from tests.test_schematic_label_interior import FIXTURE

RULE = "schematic.collinear_wire_overlap"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def wire_overlap_fixture(root: Path, *, join: bool = False) -> dict[str, str]:
    source = FIXTURE.read_text()
    source = source[: source.index(" (label ")] + ' (sheet_instances (path "/" (page "1"))))\n'
    start = "101.6" if join else "76.2"
    wire = (
        f"(wire (pts (xy {start} 71.12) (xy 127 71.12)) (stroke (width 0) (type default)) "
        '(uuid "b0000000-0000-4000-8000-000000000007"))\n '
    )
    source = source.replace(" (sheet_instances", " " + wire + "(sheet_instances")
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_collinear_wire_overlap(tmp_path: Path) -> None:
    hashes = wire_overlap_fixture(tmp_path)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["overlap_length_mm"] == ("25.4",)
    assert _scan(tmp_path, hashes) == (finding,)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (incomplete,) = _scan(tmp_path, hashes)
    assert incomplete.evidence["scan_state"] == ("incomplete",)


def test_endpoint_join_is_quiet(tmp_path: Path) -> None:
    assert not _scan(tmp_path, wire_overlap_fixture(tmp_path, join=True))


def test_overlap_is_order_and_direction_independent() -> None:
    first = WireSegment("a", (0, 0), (10, 0))
    second = WireSegment("b", (15, 0), (5, 0))
    result = overlapping_wire_segments((first, second))
    assert result == overlapping_wire_segments((second, first))
    assert result == (("a", "b", (5, 0), (10, 0), 5),)
    assert not overlapping_wire_segments((first, WireSegment("c", (5, 1), (15, 1))))
