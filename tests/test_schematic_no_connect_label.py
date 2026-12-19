"""Review no-connect markers placed on wire geometry."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_label_interior import FIXTURE

RULE = "schematic.no_connect_on_label"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def no_connect_label_fixture(root: Path, *, position: str = "90.17") -> dict[str, str]:
    source = FIXTURE.read_text()
    source = source[: source.index(" (wire ")] + (
        ' (label "TEST" (at 90.17 71.12 0) (effects (font (size 1.27 1.27))) '
        '(uuid "b0000000-0000-4000-8000-000000000006"))\n'
        ' (sheet_instances (path "/" (page "1"))))\n'
    )
    marker = f'(no_connect (at {position} 71.12) (uuid "b0000000-0000-4000-8000-000000000008"))\n '
    source = source.replace(" (sheet_instances", " " + marker + "(sheet_instances")
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


@pytest.mark.parametrize("position", ["90.17"])
def test_no_connect_on_label_is_reviewed(tmp_path: Path, position: str) -> None:
    hashes = no_connect_label_fixture(tmp_path, position=position)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["marker_uuid"] == ("b0000000-0000-4000-8000-000000000008",)
    assert len(finding.evidence["label_uuids"]) == 1
    assert _scan(tmp_path, hashes) == (finding,)


def test_free_marker_is_quiet(tmp_path: Path) -> None:
    assert not _scan(tmp_path, no_connect_label_fixture(tmp_path, position="110.49"))


def test_changed_source_is_incomplete(tmp_path: Path) -> None:
    hashes = no_connect_label_fixture(tmp_path)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["scan_state"] == ("incomplete",)
