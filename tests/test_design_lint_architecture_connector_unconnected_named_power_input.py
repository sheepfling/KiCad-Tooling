"""Guard ownership, source replay, and size for custom power-input review."""

from __future__ import annotations

import ast
import json

import pytest

from kicad_tooling.hwrepo import connector_unconnected_named_power_input
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "connector.unconnected_named_power_input"


def test_custom_power_input_rule_owns_its_predicate_in_a_bounded_connector_module() -> None:
    owner_path = HWREPO / "connector_unconnected_named_power_input.py"
    tree = ast.parse(owner_path.read_text(encoding="utf-8"), filename=owner_path.name)
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert rule.theme == "connectors"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/connector_unconnected_named_power_input.py#"
        "unconnected_named_power_input_connector_pins"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "unconnected_named_power_input_connector_pins"
        for node in tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "UnconnectedNamedPowerInputEvidence"
        for node in tree.body
    )


def test_rule_selector_and_native_fixture_switch_are_registered() -> None:
    catalog_path = HWREPO / "design-lint-rules.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    entry = next(item for item in catalog["rules"] if item["rule_id"] == RULE_ID)
    native_test = REPO_ROOT / "tests/test_connector_unconnected_named_power_input_native.py"
    native_tree = ast.parse(native_test.read_text(encoding="utf-8"), filename=native_test.name)

    assert entry["default_mode"] == "review"
    assert entry["required_native_fixtures"] == ["KICAD_RUN_NATIVE_CONNECTOR_FIXTURES"]
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "design_lint_rule"
        for node in ast.walk(native_tree)
    )
    assert connector_unconnected_named_power_input.RULE_ID == RULE_ID
