"""Review zero-length schematic wire and bus segments."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_orphan_labels import FIXTURE

RULE = "schematic.degenerate_segment"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def degenerate_segment_fixture(
    root: Path, *, kind: str = "wire", end: str = "43.18 101.6"
) -> dict[str, str]:
    source = FIXTURE.read_text().replace("(xy 43.18 101.6)", f"(xy {end})")
    if kind == "bus":
        source = source.replace("(wire (pts", "(bus (pts")
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


@pytest.mark.parametrize("kind", ("wire", "bus"))
def test_zero_length_is_reviewed(tmp_path: Path, kind: str) -> None:
    hashes = degenerate_segment_fixture(tmp_path, kind=kind, end="50.8 101.6")
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["segment_kind"] == (kind,)
    assert finding.evidence["start_mm"] == finding.evidence["end_mm"]
    assert _scan(tmp_path, hashes) == (finding,)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (incomplete,) = _scan(tmp_path, hashes)
    assert incomplete.evidence["scan_state"] == ("incomplete",)


@pytest.mark.parametrize("kind", ("wire", "bus"))
def test_nonzero_segments_are_quiet(tmp_path: Path, kind: str) -> None:
    assert not _scan(tmp_path, degenerate_segment_fixture(tmp_path, kind=kind))
