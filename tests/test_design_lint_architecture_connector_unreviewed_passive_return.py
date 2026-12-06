"""Guard the owner and source-evidence boundary for passive connector returns."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]

RULE_ID = "connector.unreviewed_passive_return_assignment"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_passive_return.py#"
    "unreviewed_passive_return_candidates"
)
SHARED_EVIDENCE_OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_pin_evidence.py#"
    "current_unreviewed_assigned_connector_pins"
)
MODULES = (
    "design_lint_connectors_unreviewed_passive_return.py",
    "design_lint_connectors_unreviewed_pin_evidence.py",
    "design_lint_connector_candidate_dispatch.py",
    "design_lint_candidate_aggregation.py",
)
TEST_MODULES = (
    "test_connector_unreviewed_passive_return.py",
    "test_design_lint_mcp_parity_unreviewed_passive_return.py",
    "test_design_lint_architecture_connector_unreviewed_passive_return.py",
    "test_numbered_return_native_fixture_lane.py",
)


def test_catalog_names_the_return_rule_owner_and_shared_evidence() -> None:
    rules = {item.rule_id: item for item in rule_catalog().rules}
    rule = rules[RULE_ID]

    assert rule.theme == "connectors"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert SHARED_EVIDENCE_OWNER in rule.implementation_refs
    assert "kicad_tooling/hwrepo/connector_identity.py#is_return_function" in (
        rule.implementation_refs
    )
    assert "KICAD_RUN_NATIVE_CONNECTOR_FIXTURES" in rule.required_native_fixtures


def test_owner_dispatcher_and_regression_modules_stay_below_500_lines() -> None:
    assert all(line_count(HWREPO / module) < IMPLEMENTATION_MAX_LINES for module in MODULES)
    assert all(
        line_count(REPO_ROOT / "tests" / module) < IMPLEMENTATION_MAX_LINES
        for module in TEST_MODULES
    )


def test_connector_dispatcher_imports_and_calls_the_theme_owner() -> None:
    path = HWREPO / "design_lint_connector_candidate_dispatch.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_connectors_unreviewed_passive_return"
        for alias in node.names
    }

    assert "unreviewed_passive_return_candidates" in imports
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "unreviewed_passive_return_candidates"
        for node in ast.walk(tree)
    )
