"""Review label anchors without source contacts."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates

FIXTURE = (
    Path(__file__).parent
    / "fixtures/design_lint/generic-component-power-input/no-connect-fault.kicad_sch"
)
RULE = "schematic.orphan_label"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def orphan_label_fixture(root: Path, *, position: str = "110.49 110.49") -> dict[str, str]:
    source = FIXTURE.read_text().replace("(at 43.18 101.6 0)", f"(at {position} 0)")
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_free_label_is_reviewed(tmp_path: Path) -> None:
    hashes = orphan_label_fixture(tmp_path)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["label_text"] == ("SIGNAL",)
    assert finding.evidence["scan_state"] == ("complete",)
    assert _scan(tmp_path, hashes) == (finding,)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (incomplete,) = _scan(tmp_path, hashes)
    assert incomplete.evidence["scan_state"] == ("incomplete",)


@pytest.mark.parametrize("position", ("43.18 101.6", "46 101.6", "50.8 101.6"))
def test_contacted_label_is_quiet(tmp_path: Path, position: str) -> None:
    assert not _scan(tmp_path, orphan_label_fixture(tmp_path, position=position))


def test_colocated_labels_are_quiet(tmp_path: Path) -> None:
    hashes = orphan_label_fixture(tmp_path)
    path = tmp_path / "root.kicad_sch"
    source = path.read_text().replace(
        "  (sheet_instances",
        '  (label "ALIAS" (at 110.49 110.49 0) (effects (font (size 1.27 1.27))) '
        '(uuid "00000040-0000-4000-8000-000000000001"))\n  (sheet_instances',
    )
    path.write_text(source)
    hashes[path.name] = sha256(source.encode()).hexdigest()
    assert not _scan(tmp_path, hashes)
