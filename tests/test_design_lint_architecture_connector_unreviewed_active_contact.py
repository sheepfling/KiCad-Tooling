"""Guard owner and evidence boundaries for active connector pinout review."""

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

RULE_ID = "connector.unreviewed_active_contact_assignment"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_active_contact.py#"
    "unreviewed_active_contact_candidates"
)
SHARED_EVIDENCE_OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_pin_evidence.py#"
    "current_unreviewed_assigned_connector_pins"
)
MODULES = (
    "design_lint_connectors_unreviewed_active_contact.py",
    "design_lint_connectors_unreviewed_passive_contact.py",
    "design_lint_connectors_unreviewed_pin_evidence.py",
    "connector_identity.py",
    "design_lint_connector_candidate_dispatch.py",
    "design_lint_candidate_aggregation.py",
)
TEST_MODULES = (
    "test_connector_unreviewed_active_contact.py",
    "test_connector_unreviewed_active_contact_native.py",
    "test_design_lint_mcp_parity_unreviewed_active_contact.py",
    "test_design_lint_architecture_connector_unreviewed_active_contact.py",
    "design_lint_fixtures/connector_unreviewed_pinout.py",
)


def test_catalog_names_the_active_contact_owner_and_native_sources() -> None:
    rules = {item.rule_id: item for item in rule_catalog().rules}
    rule = rules[RULE_ID]

    assert rule.theme == "connectors"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert SHARED_EVIDENCE_OWNER in rule.implementation_refs
    assert rule.required_native_fixtures == ("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES",)


def test_owner_support_and_regression_modules_stay_below_500_lines() -> None:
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
        and node.module == "design_lint_connectors_unreviewed_active_contact"
        for alias in node.names
    }

    assert "unreviewed_active_contact_candidates" in imports
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "unreviewed_active_contact_candidates"
        for node in ast.walk(tree)
    )
