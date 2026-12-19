"""Review coincident no-connect markers with distinct identities."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_label_interior import FIXTURE

RULE = "schematic.duplicate_no_connect"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def duplicate_no_connect_fixture(root: Path, *, separate: bool = False) -> dict[str, str]:
    source = FIXTURE.read_text()
    x = "111.76" if separate else "110.49"
    markers = (
        '(no_connect (at 110.49 71.12) (uuid "b0000000-0000-4000-8000-000000000008"))\n '
        f'(no_connect (at {x} 71.12) (uuid "b0000000-0000-4000-8000-000000000009"))\n '
    )
    source = source.replace(" (sheet_instances", " " + markers + "(sheet_instances")
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_coincident_no_connects_are_reviewed(tmp_path: Path) -> None:
    hashes = duplicate_no_connect_fixture(tmp_path)
    (finding,) = _scan(tmp_path, hashes)
    assert len(finding.evidence["marker_uuids"]) == 2
    assert _scan(tmp_path, hashes) == (finding,)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (incomplete,) = _scan(tmp_path, hashes)
    assert incomplete.evidence["scan_state"] == ("incomplete",)


def test_separate_no_connects_are_quiet(tmp_path: Path) -> None:
    assert not _scan(tmp_path, duplicate_no_connect_fixture(tmp_path, separate=True))
