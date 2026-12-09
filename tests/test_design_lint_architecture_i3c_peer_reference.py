"""Guard focused ownership and source-bound report boundaries for I3C peer review."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo import i3c_peer_reference_models, i3c_peer_reference_scan
from kicad_tooling.hwrepo import models as shared_models
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]

RULE_ID = "bus.i3c_peer_reference_review"
OWNER = "kicad_tooling/hwrepo/i3c_peer_reference_scan.py#scan_i3c_peer_reference_reviews"
MODULES = (
    "i3c_peer_reference_models.py",
    "i3c_peer_reference_scan.py",
    "i3c_peer_reference_coverage.py",
    "design_lint_i3c_peer_candidate_evidence.py",
    "design_lint_i3c_peer_candidates.py",
    "design_lint_i3c_bus_candidates.py",
)


def test_i3c_peer_reference_rule_uses_its_protocol_owner() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.theme == "interfaces"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert i3c_peer_reference_scan.scan_i3c_peer_reference_reviews.__module__.endswith(
        "i3c_peer_reference_scan"
    )
    assert all(line_count(HWREPO / name) < IMPLEMENTATION_MAX_LINES for name in MODULES)


def test_i3c_peer_coverage_models_remain_theme_owned() -> None:
    owner = HWREPO / "i3c_peer_reference_models.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    expected = {"I3cPeerReferenceBusCoverage", "I3cPeerReferenceCoverageReport"}

    assert expected <= classes
    assert all(not hasattr(shared_models, name) for name in expected)
    assert i3c_peer_reference_models.I3cPeerReferenceCoverageReport.__module__.endswith(
        "i3c_peer_reference_models"
    )
