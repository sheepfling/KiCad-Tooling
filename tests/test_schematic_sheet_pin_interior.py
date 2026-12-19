"""Review source-bound sheet pins overlapping wire interiors."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates
from tests.test_schematic_hierarchical_labels import _sources  # pyright: ignore[reportPrivateUsage]

RULE = "schematic.sheet_pin_on_wire_interior"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def sheet_pin_interior_fixture(
    root: Path, *, split: bool = False, junction: bool = False
) -> dict[str, str]:
    hashes = _sources(root, fault=False)
    path = root / "root.kicad_sch"
    source = path.read_text()

    def wire(x: str, y: str, number: int) -> str:
        return (
            f"(wire (pts (xy {x} 60.96) (xy {y} 60.96)) (stroke (width 0) (type default)) "
            f'(uuid "c0000000-0000-4000-8000-{number:012d}"))\n'
        )

    addition = (
        wire("40.64", "50", 10) + wire("50", "55.88", 11) if split else wire("40.64", "55.88", 10)
    )
    if junction:
        addition += '(junction (at 50 60.96) (diameter 0) (color 0 0 0 0) (uuid "c0000000-0000-4000-8000-000000000012"))\n'
    source = source.replace("(sheet_instances", addition + "(sheet_instances")
    path.write_text(source)
    hashes["root.kicad_sch"] = sha256(source.encode()).hexdigest()
    return hashes


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_sheet_pin_on_wire_interior(tmp_path: Path) -> None:
    hashes = sheet_pin_interior_fixture(tmp_path)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["sheet_pin_name"] == ("SIGNAL",)
    assert finding.evidence["wire_uuid"] == ("c0000000-0000-4000-8000-000000000010",)
    assert _scan(tmp_path, hashes) == (finding,)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (incomplete,) = _scan(tmp_path, hashes)
    assert incomplete.evidence["scan_state"] == ("incomplete",)


@pytest.mark.parametrize(("split", "junction"), [(True, False)])
def test_explicit_wire_endpoint_is_quiet(tmp_path: Path, split: bool, junction: bool) -> None:
    assert not _scan(tmp_path, sheet_pin_interior_fixture(tmp_path, split=split, junction=junction))


def test_sheet_pin_junction_alone_does_not_split_wire(tmp_path: Path) -> None:
    assert len(_scan(tmp_path, sheet_pin_interior_fixture(tmp_path, junction=True))) == 1
