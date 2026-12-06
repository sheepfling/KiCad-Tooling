"""Keep the connector power-input review rule in its own small owner."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.connector_lint]

RULE_ID = "connector.unreviewed_power_input_assignment"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_power_input.py#"
    "unreviewed_connected_power_input_candidates"
)
MODULES = (
    "design_lint_connectors_unreviewed_power_input.py",
    "design_lint_connectors_unreviewed_pin_evidence.py",
    "design_lint_connector_candidate_dispatch.py",
    "design_lint_candidate_aggregation.py",
)


def test_catalog_names_the_connector_power_input_review_owner() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.theme == "connectors"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_pin_evidence.py#"
        "current_unreviewed_assigned_connector_pins"
    ) in rule.implementation_refs
    assert rule.required_native_fixtures == ("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES",)


def test_owner_and_regression_suites_stay_below_500_lines() -> None:
    assert all(line_count(HWREPO / module) < IMPLEMENTATION_MAX_LINES for module in MODULES)
    for module in (
        "test_connector_unreviewed_power_input.py",
        "test_design_lint_mcp_parity_unreviewed_power_input.py",
        "test_design_lint_architecture_connector_unreviewed_power_input.py",
    ):
        assert line_count(REPO_ROOT / "tests" / module) < IMPLEMENTATION_MAX_LINES


def test_connector_dispatcher_imports_the_rule_predicate_from_its_owner() -> None:
    path = HWREPO / "design_lint_connector_candidate_dispatch.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_connectors_unreviewed_power_input"
        for alias in node.names
    }

    assert "unreviewed_connected_power_input_candidates" in imports


def test_candidate_aggregation_passes_the_current_raw_netlist_digest() -> None:
    path = HWREPO / "design_lint_candidate_aggregation.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    connector_call = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_connector_candidates"
    )

    assert any(
        keyword.arg == "netlist_sha256"
        and isinstance(keyword.value, ast.Attribute)
        and keyword.value.attr == "netlist_sha256"
        for keyword in connector_call.keywords
    )
