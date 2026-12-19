"""Review hierarchical sheet pin wire endpoint near misses."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_hierarchical_labels import _sources

RULE = "schematic.sheet_pin_near_wire_endpoint"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def _wire(root: Path, x: str) -> dict[str, str]:
    hashes = _sources(root, fault=False)
    path = root / "root.kicad_sch"
    source = path.read_bytes().replace(
        b"(sheet_instances",
        (
            f"(wire (pts (xy {x} 60.96) (xy 40 60.96)) (stroke (width 0) (type default)) "
            '(uuid "c0000000-0000-4000-8000-000000000010"))\n (sheet_instances'
        ).encode(),
    )
    path.write_bytes(source)
    hashes["root.kicad_sch"] = sha256(source).hexdigest()
    return hashes


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_sheet_pin_near_wire_endpoint(tmp_path: Path) -> None:
    hashes = _wire(tmp_path, "49.5")
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["distance_mm"] == ("0.5",)
    assert finding.evidence["sheet_pin_name"] == ("SIGNAL",)


def test_touching_sheet_pin_is_quiet(tmp_path: Path) -> None:
    hashes = _wire(tmp_path, "50")
    assert not _scan(tmp_path, hashes)


@pytest.mark.parametrize("terminal", ["label", "no_connect"])
def test_existing_terminal_at_pin_is_quiet(tmp_path: Path, terminal: str) -> None:
    hashes = _wire(tmp_path, "49.5")
    path = tmp_path / "root.kicad_sch"
    source = path.read_bytes()
    if terminal == "label":
        marker = (
            b'(label "SIGNAL" (at 50 60.96 0) (effects (font (size 1.27 1.27))) '
            b'(uuid "c0000000-0000-4000-8000-000000000011"))\n '
        )
    else:
        marker = b'(no_connect (at 50 60.96) (uuid "c0000000-0000-4000-8000-000000000011"))\n '
    source = source.replace(b"(sheet_instances", marker + b"(sheet_instances")
    path.write_bytes(source)
    hashes["root.kicad_sch"] = sha256(source).hexdigest()
    assert not _scan(tmp_path, hashes)


def test_sheet_pin_geometry_threshold_and_repeatability(tmp_path: Path) -> None:
    hashes = _wire(tmp_path, "48.72")
    assert not _scan(tmp_path, hashes)
    hashes = _wire(tmp_path, "48.73")
    assert len(_scan(tmp_path, hashes)) == 1
    assert _scan(tmp_path, hashes) == _scan(tmp_path, hashes)
