"""Architecture boundaries for the schematic duplicate-property lint."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.design_lint_fixtures.catalog_reachability_schematic_property import (
    schematic_property_rule_ids,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
]

_RULE_ID = "schematic.duplicate_value_property_conflict"
_FOOTPRINT_RULE_ID = "schematic.duplicate_footprint_property_conflict"
_METADATA_RULES = (
    (
        "schematic.duplicate_datasheet_property_conflict",
        "schematic_duplicate_datasheet_property_candidates",
    ),
    (
        "schematic.duplicate_description_property_conflict",
        "schematic_duplicate_description_property_candidates",
    ),
)
_OWNER = "kicad_tooling/hwrepo/schematic_property_checks.py#schematic_duplicate_property_conflicts"
_FOOTPRINT_OWNER = _OWNER


def test_rule_uses_a_bounded_schematic_theme_owner_and_hash_bound_adapter() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == _RULE_ID)
    predicate = HWREPO / "schematic_property_checks.py"
    adapter = HWREPO / "design_lint_schematic_property_candidates.py"
    evidence = HWREPO / "design_lint_schematic_property_candidate_evidence.py"
    integration = HWREPO / "design_lint_project_inspection.py"
    preparation = HWREPO / "design_lint_evaluation_preparation.py"
    aggregation = HWREPO / "design_lint_candidate_aggregation.py"
    suite = HWREPO.parents[1] / "tests/test_design_lint_schematic_property_integrity.py"
    casefold_suite = HWREPO.parents[1] / "tests/test_schematic_property_casefold.py"

    assert rule.theme == "schematic"
    assert rule.default_mode == "review"
    assert rule.supported_kicad_versions == ("10.0.5", "10.0.6")
    assert rule.implementation_owner == _OWNER
    assert rule.implementation_owner in rule.implementation_refs
    assert all(
        line_count(path) < IMPLEMENTATION_MAX_LINES
        for path in (predicate, adapter, evidence, suite, casefold_suite)
    )

    predicate_tree = ast.parse(predicate.read_text(encoding="utf-8"))
    adapter_tree = ast.parse(adapter.read_text(encoding="utf-8"))
    evidence_tree = ast.parse(evidence.read_text(encoding="utf-8"))
    integration_tree = ast.parse(integration.read_text(encoding="utf-8"))
    preparation_tree = ast.parse(preparation.read_text(encoding="utf-8"))
    aggregation_tree = ast.parse(aggregation.read_text(encoding="utf-8"))

    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "schematic_duplicate_property_conflicts"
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
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "from_source_evidence"
        for node in ast.walk(adapter_tree)
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for node in ast.walk(adapter_tree)
    )
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "project_schematic_property_candidate_evidence"
        for node in evidence_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "SchematicPropertyCandidate"
        for node in evidence_tree.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "schematic_property_integrity_candidates"
        for node in ast.walk(integration_tree)
    )
    assert any(
        isinstance(node, ast.keyword)
        and node.arg == "schematic_property_candidates"
        and isinstance(node.value, ast.Tuple)
        and any(
            isinstance(element, ast.Starred)
            and isinstance(element.value, ast.Name)
            and element.value.id == "schematic_property_candidates"
            for element in node.value.elts
        )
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


def test_footprint_rule_uses_the_shared_typed_property_scan() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == _FOOTPRINT_RULE_ID)
    predicate = HWREPO / "schematic_property_checks.py"
    adapter = HWREPO / "design_lint_schematic_property_candidates.py"
    evidence = HWREPO / "design_lint_schematic_property_candidate_evidence.py"
    suite = HWREPO.parents[1] / "tests/test_design_lint_schematic_property_integrity.py"
    casefold_suite = HWREPO.parents[1] / "tests/test_schematic_property_casefold.py"

    assert rule.theme == "schematic"
    assert rule.default_mode == "review"
    assert rule.supported_kicad_versions == ("10.0.5", "10.0.6")
    assert rule.implementation_owner == _FOOTPRINT_OWNER
    assert rule.implementation_owner in rule.implementation_refs
    assert all(
        line_count(path) < IMPLEMENTATION_MAX_LINES
        for path in (predicate, adapter, evidence, suite, casefold_suite)
    )

    predicate_tree = ast.parse(predicate.read_text(encoding="utf-8"))
    adapter_tree = ast.parse(adapter.read_text(encoding="utf-8"))
    evidence_tree = ast.parse(evidence.read_text(encoding="utf-8"))
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "schematic_duplicate_property_conflicts"
        for node in predicate_tree.body
    )
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "schematic_property_integrity_candidates"
        for node in adapter_tree.body
    )
    assert any(
        isinstance(node, ast.Constant) and node.value == _FOOTPRINT_RULE_ID
        for node in ast.walk(adapter_tree)
    )
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "schematic_duplicate_footprint_property_candidates"
        for node in adapter_tree.body
    )
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "project_schematic_property_candidate_evidence"
        for node in evidence_tree.body
    )


@pytest.mark.parametrize(("rule_id", "wrapper"), _METADATA_RULES)
def test_metadata_property_rules_share_the_bounded_source_owner(rule_id: str, wrapper: str) -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == rule_id)
    predicate = HWREPO / "schematic_property_checks.py"
    adapter = HWREPO / "design_lint_schematic_property_candidates.py"
    evidence = HWREPO / "design_lint_schematic_property_candidate_evidence.py"
    tests_root = HWREPO.parents[1] / "tests"
    paths = (
        predicate,
        adapter,
        evidence,
        tests_root / "test_schematic_metadata_property_integrity.py",
        tests_root / "test_schematic_geometry_native_duplicate_value_property.py",
        tests_root / "test_design_lint_mcp_parity_schematic_metadata_properties.py",
        tests_root / "test_schematic_property_architecture.py",
    )

    assert rule.theme == "schematic"
    assert rule.default_mode == "review"
    assert rule.supported_kicad_versions == ("10.0.5", "10.0.6")
    assert rule.implementation_owner == _OWNER
    assert rule.implementation_owner in rule.implementation_refs
    assert all(line_count(path) < IMPLEMENTATION_MAX_LINES for path in paths)
    adapter_tree = ast.parse(adapter.read_text(encoding="utf-8"))
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == wrapper for node in adapter_tree.body
    )
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "schematic_duplicate_property_conflicts"
        for node in ast.parse(predicate.read_text(encoding="utf-8")).body
    )


def test_metadata_property_rules_are_in_catalog_reachability_inputs() -> None:
    assert {
        "schematic.duplicate_datasheet_property_conflict",
        "schematic.duplicate_description_property_conflict",
    } <= schematic_property_rule_ids()
