"""Review conflicting child label shapes within a sheet occurrence."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_hierarchical_labels import _sources

RULE = "schematic.conflicting_hierarchical_label_shapes"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def _conflict(root: Path, *, different: bool = True) -> dict[str, str]:
    hashes = _sources(root, fault=False)
    path = root / "channel.kicad_sch"
    source = path.read_bytes()
    start, end = source.index(b"(hierarchical_label"), source.index(b"(sheet_instances")
    label = source[start:end]
    duplicate = label.replace(
        b"c0000000-0000-4000-8000-000000000005",
        b"c0000000-0000-4000-8000-000000000015",
    )
    if different:
        duplicate = duplicate.replace(b"(shape input)", b"(shape output)")
    source = source[:end] + duplicate + source[end:]
    path.write_bytes(source)
    hashes["channel.kicad_sch"] = sha256(source).hexdigest()
    return hashes


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_conflicting_child_shapes(tmp_path: Path) -> None:
    hashes = _conflict(tmp_path)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["label_shapes"] == ("input", "output")
    assert len(finding.evidence["label_uuids"]) == 2


def test_equal_child_shapes_are_quiet(tmp_path: Path) -> None:
    assert not _scan(tmp_path, _conflict(tmp_path, different=False))


def test_conflict_scan_is_repeatable(tmp_path: Path) -> None:
    hashes = _conflict(tmp_path)
    assert _scan(tmp_path, hashes) == _scan(tmp_path, hashes)
    (tmp_path / "channel.kicad_sch").write_bytes(b"changed")
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["scan_state"] == ("incomplete",)
