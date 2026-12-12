"""Architecture boundaries for the schematic duplicate-property lint."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
]

_RULE_ID = "schematic.duplicate_value_property_conflict"
_OWNER = (
    "kicad_tooling/hwrepo/schematic_property_checks.py#schematic_duplicate_value_property_conflicts"
)


def test_rule_uses_a_bounded_schematic_theme_owner_and_hash_bound_adapter() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == _RULE_ID)
    predicate = HWREPO / "schematic_property_checks.py"
    adapter = HWREPO / "design_lint_schematic_property_candidates.py"
    integration = HWREPO / "design_lint_project_inspection.py"
    preparation = HWREPO / "design_lint_evaluation_preparation.py"
    aggregation = HWREPO / "design_lint_candidate_aggregation.py"
    suite = HWREPO.parents[1] / "tests/test_design_lint_schematic_property_integrity.py"

    assert rule.theme == "schematic"
    assert rule.default_mode == "review"
    assert rule.supported_kicad_versions == ("10.0.5", "10.0.6")
    assert rule.implementation_owner == _OWNER
    assert rule.implementation_owner in rule.implementation_refs
    assert all(line_count(path) < IMPLEMENTATION_MAX_LINES for path in (predicate, adapter, suite))

    predicate_tree = ast.parse(predicate.read_text(encoding="utf-8"))
    adapter_tree = ast.parse(adapter.read_text(encoding="utf-8"))
    integration_tree = ast.parse(integration.read_text(encoding="utf-8"))
    preparation_tree = ast.parse(preparation.read_text(encoding="utf-8"))
    aggregation_tree = ast.parse(aggregation.read_text(encoding="utf-8"))

    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "schematic_duplicate_value_property_conflicts"
        for node in predicate_tree.body
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "kicad_sexpr"
        and any(item.name == "sexpr_atoms" for item in node.names)
        for node in predicate_tree.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "verified_schematic_sources"
        for node in ast.walk(adapter_tree)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "schematic_duplicate_value_property_candidates"
        for node in ast.walk(integration_tree)
    )
    assert any(
        isinstance(node, ast.keyword)
        and node.arg == "schematic_property_candidates"
        and isinstance(node.value, ast.Name)
        and node.value.id == "schematic_property_candidates"
        for node in ast.walk(integration_tree)
    )
    assert any(
        isinstance(node, ast.keyword)
        and node.arg == "schematic_property_candidates"
        and isinstance(node.value, ast.Attribute)
        and node.value.attr == "schematic_property_candidates"
        for node in ast.walk(preparation_tree)
    )
    assert any(
        isinstance(node, ast.Attribute) and node.attr == "schematic_property_candidates"
        for node in ast.walk(aggregation_tree)
    )
