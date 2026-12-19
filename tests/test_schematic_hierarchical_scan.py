"""Verify shared hierarchy capture and independent rule policy."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_hierarchical_labels import _sources

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
]


def test_hierarchy_rules_share_capture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import kicad_tooling.hwrepo.design_lint_hierarchical_scan as scan

    hashes = _sources(tmp_path, fault=True)
    child = tmp_path / "channel.kicad_sch"
    source = child.read_bytes().replace(b"(shape input)", b"(shape output)")
    label = source[source.index(b"(hierarchical_label") : source.index(b"(sheet_instances")]
    matching_name = label.replace(b'"OTHER"', b'"SIGNAL"').replace(
        b"c0000000-0000-4000-8000-000000000005",
        b"c0000000-0000-4000-8000-000000000006",
    )
    source = source.replace(b"(sheet_instances", matching_name + b"(sheet_instances")
    child.write_bytes(source)
    hashes["channel.kicad_sch"] = sha256(source).hexdigest()
    parent = tmp_path / "root.kicad_sch"
    parent_source = parent.read_bytes().replace(
        b"(sheet_instances",
        b'(wire (pts (xy 49.5 60.96) (xy 40 60.96)) (stroke (width 0) (type default)) '
        b'(uuid "c0000000-0000-4000-8000-000000000010"))\n (sheet_instances',
    )
    parent.write_bytes(parent_source)
    hashes["root.kicad_sch"] = sha256(parent_source).hexdigest()
    original = scan.verified_schematic_sources
    calls: list[bool] = []

    def capture(*args):
        calls.append(True)
        return original(*args)

    monkeypatch.setattr(scan, "verified_schematic_sources", capture)
    rules = tuple(
        DesignLintRuleOverride(rule_id=rule, mode="review", reason="Synthetic")
        for rule in (
            "schematic.hierarchical_label_mismatch",
            "schematic.hierarchical_label_shape_mismatch",
            "schematic.sheet_pin_near_wire_endpoint",
        )
    )
    assert not hierarchical_review_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, None, "10.0.5", ()
    )
    findings = hierarchical_review_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, None, "10.0.5", rules
    )
    assert len(calls) == 1
    assert {item.rule_id for item in findings} == {rule.rule_id for rule in rules}
    child.write_bytes(b"changed")
    incomplete = hierarchical_review_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, None, "10.0.5", rules
    )
    assert len(calls) == 2
    assert all(item.evidence["scan_state"] == ("incomplete",) for item in incomplete)
