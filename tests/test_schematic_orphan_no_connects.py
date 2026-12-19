"""Review no-connect markers without source contacts."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates

FIXTURE = (
    Path(__file__).parent
    / "fixtures/design_lint/generic-component-power-input/no-connect-fault.kicad_sch"
)
RULE = "schematic.orphan_no_connect"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def orphan_no_connect_fixture(root: Path, *, position: str = "110.49 110.49") -> dict[str, str]:
    source = FIXTURE.read_text().replace(
        "(no_connect (at 50.8 104.14)", f"(no_connect (at {position})"
    )
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


def test_free_marker_is_reviewed(tmp_path: Path) -> None:
    hashes = orphan_no_connect_fixture(tmp_path)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["marker_uuid"] == ("00000038-0000-4000-8000-000000000001",)
    assert _scan(tmp_path, hashes) == (finding,)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (incomplete,) = _scan(tmp_path, hashes)
    assert incomplete.evidence["scan_state"] == ("incomplete",)


@pytest.mark.parametrize("position", ("50.8 104.14", "46 101.6", "43.18 101.6"))
def test_contacted_marker_is_quiet(tmp_path: Path, position: str) -> None:
    assert not _scan(tmp_path, orphan_no_connect_fixture(tmp_path, position=position))


def test_unsupported_symbol_geometry_is_incomplete(tmp_path: Path) -> None:
    hashes = orphan_no_connect_fixture(tmp_path)
    path = tmp_path / "root.kicad_sch"
    source = path.read_text().replace("(unit 1)", "(unit 2)", 1)
    path.write_text(source)
    hashes[path.name] = sha256(source.encode()).hexdigest()
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["scan_state"] == ("incomplete",)


def test_virtual_symbol_pin_contact_is_not_orphaned(tmp_path: Path) -> None:
    hashes = orphan_no_connect_fixture(tmp_path, position="50.8 104.14")
    path = tmp_path / "root.kicad_sch"
    source = path.read_text().replace('"U1"', '"#PWR1"')
    path.write_text(source)
    hashes[path.name] = sha256(source.encode()).hexdigest()
    assert not _scan(tmp_path, hashes)
