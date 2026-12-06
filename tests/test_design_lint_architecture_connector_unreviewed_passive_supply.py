"""Guard source ownership and size for passive connector supply coverage."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.connector_lint]

RULE_ID = "connector.unreviewed_passive_supply_assignment"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_passive_supply.py#"
    "unreviewed_passive_supply_candidates"
)
SHARED_EVIDENCE_OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_pin_evidence.py#"
    "current_unreviewed_assigned_connector_pins"
)
MODULES = (
    "design_lint_connectors_unreviewed_passive_supply.py",
    "design_lint_connectors_unreviewed_pin_evidence.py",
    "design_lint_connector_candidate_dispatch.py",
    "design_lint_candidate_aggregation.py",
)


def test_catalog_names_the_passive_supply_rule_owner_and_shared_evidence() -> None:
    rules = {item.rule_id: item for item in rule_catalog().rules}
    rule = rules[RULE_ID]

    assert rule.theme == "connectors"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert SHARED_EVIDENCE_OWNER in rule.implementation_refs
    assert "kicad_tooling/hwrepo/connector_identity.py#connector_power_function_key" in (
        rule.implementation_refs
    )


def test_rule_and_regression_modules_stay_below_500_lines() -> None:
    assert all(line_count(HWREPO / module) < IMPLEMENTATION_MAX_LINES for module in MODULES)
    for module in (
        "test_connector_unreviewed_passive_supply.py",
        "test_connector_unreviewed_passive_supply_native.py",
        "test_design_lint_mcp_parity_unreviewed_passive_supply.py",
        "test_design_lint_architecture_connector_unreviewed_passive_supply.py",
    ):
        assert line_count(REPO_ROOT / "tests" / module) < IMPLEMENTATION_MAX_LINES


def test_connector_dispatcher_imports_the_predicate_from_the_rule_owner() -> None:
    path = HWREPO / "design_lint_connector_candidate_dispatch.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_connectors_unreviewed_passive_supply"
        for alias in node.names
    }

    assert "unreviewed_passive_supply_candidates" in imports
