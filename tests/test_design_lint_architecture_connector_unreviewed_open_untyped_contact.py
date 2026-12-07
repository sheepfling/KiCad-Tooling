"""Guard untyped connector contact rule ownership and review boundaries."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "connector.unreviewed_open_untyped_contact"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_open_untyped_contact.py#"
    "unreviewed_open_untyped_contact_candidates"
)
MODULES = (
    "design_lint_connectors_unreviewed_open_untyped_contact.py",
    "design_lint_connectors_unreviewed_pin_evidence.py",
    "connector_identity.py",
    "design_lint_connector_candidate_dispatch.py",
    "design_lint_candidate_aggregation.py",
)
TEST_MODULES = (
    "test_connector_unreviewed_open_untyped_contact.py",
    "test_connector_unreviewed_open_untyped_contact_native.py",
    "test_design_lint_mcp_parity_unreviewed_open_untyped_contact.py",
    "test_design_lint_architecture_connector_unreviewed_open_untyped_contact.py",
    "design_lint_fixtures/connector_unreviewed_pinout.py",
)


def test_catalog_names_untyped_contact_owner_and_source_bound_native_lane() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.theme == "connectors"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert rule.required_native_fixtures == ("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES",)
    assert "do not establish the pin role" in rule.limitations[1]


def test_owner_and_regression_modules_stay_below_500_lines() -> None:
    assert all(line_count(HWREPO / module) < IMPLEMENTATION_MAX_LINES for module in MODULES)
    assert all(
        line_count(REPO_ROOT / "tests" / module) < IMPLEMENTATION_MAX_LINES
        for module in TEST_MODULES
    )


def test_dispatcher_imports_and_calls_the_theme_owner() -> None:
    path = HWREPO / "design_lint_connector_candidate_dispatch.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_connectors_unreviewed_open_untyped_contact"
        for alias in node.names
    }

    assert "unreviewed_open_untyped_contact_candidates" in imports
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "unreviewed_open_untyped_contact_candidates"
        for node in ast.walk(tree)
    )
