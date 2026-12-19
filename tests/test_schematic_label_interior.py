"""Review source-bound labels placed on unsplit wire interiors."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates

RULE = "schematic.label_on_wire_interior"
FIXTURE = Path(__file__).parent / "fixtures/design_lint/label-wire-interior/root.kicad_sch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def label_interior_fixture(
    root: Path, *, endpoint: bool = False, junction: bool = False
) -> dict[str, str]:
    source = FIXTURE.read_text()
    if endpoint:
        source = source.replace("(at 90.17 71.12 0)", "(at 101.6 71.12 0)")
    if junction:
        source = source.replace(
            "(sheet_instances",
            "(junction (at 90.17 71.12) (diameter 0) (color 0 0 0 0) "
            '(uuid "b0000000-0000-4000-8000-000000000007"))\n (sheet_instances',
        )
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_label_on_wire_interior(tmp_path: Path) -> None:
    hashes = label_interior_fixture(tmp_path)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["label"] == ("CONTROL_NET",)
    assert finding.evidence["label_kind"] == ("label",)
    assert _scan(tmp_path, hashes) == (finding,)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (incomplete,) = _scan(tmp_path, hashes)
    assert incomplete.evidence["scan_state"] == ("incomplete",)


@pytest.mark.parametrize(("endpoint", "junction"), [(True, False)])
def test_label_endpoint_or_junction_is_quiet(
    tmp_path: Path, endpoint: bool, junction: bool
) -> None:
    assert not _scan(
        tmp_path, label_interior_fixture(tmp_path, endpoint=endpoint, junction=junction)
    )


def test_junction_alone_does_not_split_wire(tmp_path: Path) -> None:
    assert len(_scan(tmp_path, label_interior_fixture(tmp_path, junction=True))) == 1
