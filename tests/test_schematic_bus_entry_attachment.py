"""Review missing source bus-entry attachments."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_hierarchical_scan import hierarchical_review_candidates

RULE = "schematic.bus_entry_attachment_missing"
FIXTURE = Path(__file__).parent / "fixtures/design_lint/bus-entry-attachment/root.kicad_sch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def bus_entry_fixture(root: Path, *, missing: str = "") -> dict[str, str]:
    source = FIXTURE.read_text()
    if missing == "bus":
        source = source.replace("(at 40.64 48.26)", "(at 41.91 48.26)").replace(
            "(xy 43.18 45.72)", "(xy 44.45 45.72)"
        )
    elif missing == "wire":
        source = source.replace("(xy 43.18 45.72)", "(xy 44.45 45.72)")
    (root / "root.kicad_sch").write_text(source)
    return {"root.kicad_sch": sha256(source.encode()).hexdigest()}


def _scan(root: Path, hashes: dict[str, str]):
    rule = DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic")
    return hierarchical_review_candidates(
        root, "root.kicad_sch", ".", hashes, None, "10.0.5", (rule,)
    )


@pytest.mark.parametrize(
    ("missing", "bus", "wire"), [("bus", "False", "True"), ("wire", "True", "False")]
)
def test_missing_bus_entry_attachment(tmp_path: Path, missing: str, bus: str, wire: str) -> None:
    hashes = bus_entry_fixture(tmp_path, missing=missing)
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["bus_contact"] == (bus,)
    assert finding.evidence["wire_endpoint_contact"] == (wire,)
    assert _scan(tmp_path, hashes) == (finding,)


def test_attached_bus_entry_is_quiet(tmp_path: Path) -> None:
    assert not _scan(tmp_path, bus_entry_fixture(tmp_path))


def test_stale_source_is_incomplete(tmp_path: Path) -> None:
    hashes = bus_entry_fixture(tmp_path)
    (tmp_path / "root.kicad_sch").write_text("changed")
    (finding,) = _scan(tmp_path, hashes)
    assert finding.evidence["scan_state"] == ("incomplete",)
