"""Guard the owner and shared evidence boundary for connector power-output coverage."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.connector_lint]

RULE_ID = "connector.unreviewed_power_output_assignment"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_power_output.py#"
    "unreviewed_connected_power_output_candidates"
)
MODULES = (
    "design_lint_connectors_unreviewed_power_output.py",
    "design_lint_connectors_unreviewed_pin_evidence.py",
    "design_lint_connector_candidate_dispatch.py",
    "design_lint_candidate_aggregation.py",
)


def test_catalog_names_the_connector_power_output_review_owner() -> None:
    rules = {item.rule_id: item for item in rule_catalog().rules}
    rule = rules[RULE_ID]
    input_rule = rules["connector.unreviewed_power_input_assignment"]
    shared_owner = (
        "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_pin_evidence.py#"
        "current_unreviewed_assigned_connector_pins"
    )

    assert rule.theme == "connectors"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert shared_owner in rule.implementation_refs
    assert shared_owner in input_rule.implementation_refs


def test_owner_and_regression_suites_stay_below_500_lines() -> None:
    assert all(line_count(HWREPO / module) < IMPLEMENTATION_MAX_LINES for module in MODULES)
    for module in (
        "test_connector_unreviewed_power_output.py",
        "test_design_lint_mcp_parity_unreviewed_power_output.py",
        "test_design_lint_architecture_connector_unreviewed_power_output.py",
    ):
        assert line_count(REPO_ROOT / "tests" / module) < IMPLEMENTATION_MAX_LINES


def test_connector_dispatcher_imports_the_rule_predicate_from_its_owner() -> None:
    path = HWREPO / "design_lint_connector_candidate_dispatch.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_connectors_unreviewed_power_output"
        for alias in node.names
    }

    assert "unreviewed_connected_power_output_candidates" in imports


def test_candidate_aggregation_already_passes_the_current_raw_netlist_digest() -> None:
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
