"""Review exact parent and child hierarchical interface names."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_labels import hierarchical_label_candidates
from kicad_tooling.hwrepo.schematic_hierarchical_labels import hierarchical_label_mismatches

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.design_lint_rule(rule_id="schematic.hierarchical_label_mismatch"),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/erc-hier-label"


def _sources(root: Path, *, fault: bool) -> dict[str, str]:
    parent = (FIXTURES / "root.kicad_sch").read_bytes()
    child = (FIXTURES / "channel.kicad_sch").read_bytes()
    if fault:
        child = child.replace(b'"SIGNAL"', b'"OTHER"')
    (root / "root.kicad_sch").write_bytes(parent)
    (root / "channel.kicad_sch").write_bytes(child)
    return {
        "root.kicad_sch": sha256(parent).hexdigest(),
        "channel.kicad_sch": sha256(child).hexdigest(),
    }


def test_mismatched_child_label(tmp_path: Path) -> None:
    hashes = _sources(tmp_path, fault=True)
    (finding,) = hierarchical_label_mismatches(tmp_path, "root.kicad_sch", ".", hashes)
    assert finding.parent_only == ("SIGNAL",)
    assert finding.child_only == ("OTHER",)
    assert finding.parent_anchors[0].name == "SIGNAL"
    assert finding.child_anchors[0].name == "OTHER"
    assert finding.child_sha256 == hashes["channel.kicad_sch"]
    override = DesignLintRuleOverride(
        rule_id="schematic.hierarchical_label_mismatch", mode="review", reason="Synthetic"
    )
    assert not hierarchical_label_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, None, "10.0.5", ()
    )
    (candidate,) = hierarchical_label_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, None, "10.0.5", (override,)
    )
    assert candidate.evidence["parent_only"] == ("SIGNAL",)
    assert candidate.evidence["parent_pin_uuids"] == ("c0000000-0000-4000-8000-000000000003",)
    with pytest.raises(ValueError, match="must match source evidence"):
        replace(candidate, evidence={"parent_only": ("OTHER",)})
    (tmp_path / "channel.kicad_sch").write_bytes(b"changed")
    (incomplete,) = hierarchical_label_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, None, "10.0.5", (override,)
    )
    assert incomplete.evidence["scan_state"] == ("incomplete",)


def test_matching_child_label(tmp_path: Path) -> None:
    hashes = _sources(tmp_path, fault=False)
    assert not hierarchical_label_mismatches(tmp_path, "root.kicad_sch", ".", hashes)


def test_reused_sheet_occurrences(tmp_path: Path) -> None:
    hashes = _sources(tmp_path, fault=True)
    root = (tmp_path / "root.kicad_sch").read_text()
    sheet_start = root.index("(sheet (at")
    sheet_end = root.index("(sheet_instances")
    sheet = root[sheet_start:sheet_end]
    duplicate = sheet.replace("Channel", "ChannelB").replace(
        "c0000000-0000-4000-8000-000000000002", "c0000000-0000-4000-8000-000000000012"
    )
    root = root[:sheet_end] + duplicate + root[sheet_end:]
    (tmp_path / "root.kicad_sch").write_text(root)
    hashes["root.kicad_sch"] = sha256(root.encode()).hexdigest()
    findings = hierarchical_label_mismatches(tmp_path, "root.kicad_sch", ".", hashes)
    assert len(findings) == 2
    assert len({item.sheet_instance_path for item in findings}) == 2
    assert {item.child_sha256 for item in findings} == {hashes["channel.kicad_sch"]}
