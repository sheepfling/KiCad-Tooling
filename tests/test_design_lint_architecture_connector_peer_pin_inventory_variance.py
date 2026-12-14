"""Guard ownership and focused selectors for connector inventory review."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.design_lint_rule_selector_support import collect_rule_nodes
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

RULE_ID = "connector.footprint_peer_pin_inventory_variance_part_id"
OWNER = "kicad_tooling/hwrepo/connector_footprint_peer_pin_inventory_variance.py"
DISPATCHER = "kicad_tooling/hwrepo/design_lint_connector_footprint_candidates.py"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.architecture,
    pytest.mark.evidence_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_has_a_focused_source_bound_theme_owner() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    owner_path = HWREPO / "connector_footprint_peer_pin_inventory_variance.py"
    dispatcher_path = HWREPO / "design_lint_connector_footprint_candidates.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"), filename=owner_path.name)
    dispatcher_tree = ast.parse(
        dispatcher_path.read_text(encoding="utf-8"), filename=dispatcher_path.name
    )
    definitions = {
        node.name
        for node in ast.walk(owner_tree)
        if isinstance(node, (ast.FunctionDef, ast.ClassDef))
    }
    owner_function = "connector_footprint_peer_pin_inventory_variances"
    imports_owner = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "connector_footprint_peer_pin_inventory_variance"
        and any(alias.name == owner_function for alias in node.names)
        for node in dispatcher_tree.body
    )
    dispatches_owner = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == owner_function
        for node in ast.walk(dispatcher_tree)
    )

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert line_count(dispatcher_path) < IMPLEMENTATION_MAX_LINES
    assert imports_owner and dispatches_owner
    owner_ref = f"{OWNER}#{owner_function}"
    assert rule.default_mode == "off"
    assert rule.implementation_owner == owner_ref
    assert owner_ref in rule.implementation_refs
    assert f"{OWNER}#ConnectorPeerPinInventoryEvidence" in rule.implementation_refs
    assert f"{OWNER}#ConnectorPeerPinInventoryCandidate" in rule.implementation_refs
    assert "connectors" in str(rule.theme)
    assert "ConnectorPeerPinInventoryEvidence" in definitions
    assert "ConnectorPeerPinInventoryCandidate" in definitions
    assert owner_function in definitions


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_selector_collects_its_fault_and_control_suite() -> None:
    result = collect_rule_nodes(
        RULE_ID,
        test_paths=("tests/test_connector_footprint_peer_pin_inventory_variance.py",),
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "test_exact_part_peer_pin_inventory_difference_is_default_off_review" in result.stdout
    assert "test_incomplete_or_ambiguous_peer_identity_stays_quiet" in result.stdout
