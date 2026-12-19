"""Review duplicate source UUIDs across top-level schematic objects."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_label_interior import FIXTURE

RULE = "schematic.object_uuid_collision"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def identity_fixture(root: Path, *, separate: bool = False) -> dict[str, str]:
    source = FIXTURE.read_text()
    uuid = (
        "b0000000-0000-4000-8000-000000000007"
        if separate
        else "b0000000-0000-4000-8000-000000000005"
    )
    source = source.replace('(uuid "b0000000-0000-4000-8000-000000000006")', f'(uuid "{uuid}")')
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_cross_kind_uuid_collision_is_reviewed(tmp_path: Path) -> None:
    hashes = identity_fixture(tmp_path)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["object_kinds"] == ("label", "wire")
    assert _scan(tmp_path, hashes) == (finding,)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (incomplete,) = _scan(tmp_path, hashes)
    assert incomplete.evidence["scan_state"] == ("incomplete",)


def test_distinct_object_uuids_are_quiet(tmp_path: Path) -> None:
    assert not _scan(tmp_path, identity_fixture(tmp_path, separate=True))
