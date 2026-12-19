"""Review duplicate sheet pin names within each source occurrence."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_hierarchical_labels import _sources

RULE = "schematic.duplicate_sheet_pin_name"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def _duplicate(root: Path) -> dict[str, str]:
    hashes = _sources(root, fault=False)
    path = root / "root.kicad_sch"
    source = path.read_bytes()
    start = source.index(b'(pin "SIGNAL"')
    end = source.index(b"(instances", start)
    original = source[start:end].rstrip()
    duplicate = original.replace(
        b"c0000000-0000-4000-8000-000000000003",
        b"c0000000-0000-4000-8000-000000000013",
    )
    source = source[:end] + duplicate + b"\n " + source[end:]
    path.write_bytes(source)
    hashes["root.kicad_sch"] = sha256(source).hexdigest()
    return hashes


def test_duplicate_sheet_pin_names(tmp_path: Path) -> None:
    hashes = _duplicate(tmp_path)
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    (finding,) = hierarchical_review_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )
    assert len(finding.evidence["parent_pin_uuids"]) == 2
    assert finding.evidence["label"] == ("SIGNAL",)


def test_unique_sheet_pin_names(tmp_path: Path) -> None:
    hashes = _sources(tmp_path, fault=False)
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    assert not hierarchical_review_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_duplicate_sheet_pin_scan_is_repeatable(tmp_path: Path) -> None:
    hashes = _duplicate(tmp_path)
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")

    def scan():
        return hierarchical_review_candidates(
            tmp_path, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
        )

    assert scan() == scan()
    (tmp_path / "root.kicad_sch").write_bytes(b"changed")
    (finding,) = scan()
    assert finding.evidence["scan_state"] == ("incomplete",)
