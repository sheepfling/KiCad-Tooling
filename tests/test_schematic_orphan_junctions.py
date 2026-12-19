"""Review junction markers without incident wires."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_label_interior import FIXTURE

RULE = "schematic.orphan_junction"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def junction_fixture(root: Path, *, position: str = "110.49") -> dict[str, str]:
    source = FIXTURE.read_text()
    marker = (
        f"(junction (at {position} 71.12) (diameter 0) (color 0 0 0 0) "
        '(uuid "b0000000-0000-4000-8000-000000000008"))\n '
    )
    source = source.replace(" (sheet_instances", " " + marker + "(sheet_instances")
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_junction_without_wire_is_reviewed(tmp_path: Path) -> None:
    hashes = junction_fixture(tmp_path)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["junction_uuid"] == ("b0000000-0000-4000-8000-000000000008",)
    assert _scan(tmp_path, hashes) == (finding,)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (incomplete,) = _scan(tmp_path, hashes)
    assert incomplete.evidence["scan_state"] == ("incomplete",)


@pytest.mark.parametrize("position", ["90.17", "101.6"])
def test_junction_on_wire_is_quiet(tmp_path: Path, position: str) -> None:
    assert not _scan(tmp_path, junction_fixture(tmp_path, position=position))
