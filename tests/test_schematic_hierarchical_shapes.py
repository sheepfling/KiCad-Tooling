"""Review declared hierarchical interface shapes for matching names."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_shapes import hierarchical_shape_candidates
from kicad_tooling.hwrepo.schematic_hierarchical_labels import hierarchical_shape_mismatches
from tests.test_schematic_hierarchical_labels import _sources

RULE = "schematic.hierarchical_label_shape_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def test_different_shapes_are_reviewed(tmp_path: Path) -> None:
    hashes = _sources(tmp_path, fault=False)
    child = tmp_path / "channel.kicad_sch"
    source = child.read_bytes().replace(b"(shape input)", b"(shape output)")
    child.write_bytes(source)
    hashes["channel.kicad_sch"] = sha256(source).hexdigest()
    (finding,) = hierarchical_shape_mismatches(tmp_path, "root.kicad_sch", ".", hashes)
    assert finding.parent[0].shape == "input"
    assert finding.child[0].shape == "output"
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    assert not hierarchical_shape_candidates(tmp_path, "root.kicad_sch", ".", hashes, "10.0.5", ())
    (candidate,) = hierarchical_shape_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, "10.0.5", (rule,)
    )
    assert candidate.evidence["child_shapes"] == ("output",)
    with pytest.raises(ValueError, match="must match source evidence"):
        replace(candidate, evidence={})


def test_matching_shapes_are_quiet(tmp_path: Path) -> None:
    hashes = _sources(tmp_path, fault=False)
    assert not hierarchical_shape_mismatches(tmp_path, "root.kicad_sch", ".", hashes)


def test_shape_scan_is_repeatable(tmp_path: Path) -> None:
    hashes = _sources(tmp_path, fault=False)
    child = tmp_path / "channel.kicad_sch"
    source = child.read_bytes().replace(b"(shape input)", b"(shape output)")
    child.write_bytes(source)
    hashes["channel.kicad_sch"] = sha256(source).hexdigest()
    first = hierarchical_shape_mismatches(tmp_path, "root.kicad_sch", ".", hashes)
    assert first
    assert first == hierarchical_shape_mismatches(tmp_path, "root.kicad_sch", ".", hashes)


def test_unknown_shape_is_incomplete(tmp_path: Path) -> None:
    hashes = _sources(tmp_path, fault=False)
    child = tmp_path / "channel.kicad_sch"
    source = child.read_bytes().replace(b"(shape input)", b"(shape unknown)")
    child.write_bytes(source)
    hashes["channel.kicad_sch"] = sha256(source).hexdigest()
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    (finding,) = hierarchical_shape_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, "10.0.5", (rule,)
    )
    assert finding.evidence["scan_state"] == ("incomplete",)
