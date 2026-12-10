"""Keep the debug connector heuristic in focused interface-owned modules."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]

RULE_ID = "bus.debug_generic_connector_pair_review"
MODULES = (
    "debug_connector_models.py",
    "debug_connector_candidates.py",
    "design_lint_debug_connector_candidates.py",
    "design_lint_debug_connector_candidate_evidence.py",
    "design_lint_bus_candidates.py",
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_predicate_has_a_debug_connector_owned_implementation() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/debug_connector_candidates.py#generic_debug_connector_pairs"
    )
    assert rule.implementation_owner in rule.implementation_refs


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_debug_connector_modules_stay_below_review_limit() -> None:
    counts = {
        name: len((HWREPO / name).read_text(encoding="utf-8").splitlines()) for name in MODULES
    }

    assert all(count < 500 for count in counts.values()), counts


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_bus_coordinator_only_adapts_the_debug_connector_review() -> None:
    module = HWREPO / "design_lint_bus_candidates.py"
    tree = ast.parse(module.read_text(encoding="utf-8"), filename=module.name)
    calls = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }

    assert "debug_connector_pair_review_candidates" in calls
    assert "generic_debug_connector_pairs" not in calls


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_debug_connector_source_uses_typed_assignment_and_read_only_contacts() -> None:
    module = HWREPO / "debug_connector_candidates.py"
    tree = ast.parse(module.read_text(encoding="utf-8"), filename=module.name)
    recognized = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_recognized_debug_endpoint_pairs"
    )
    role_check = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_source_map_covers_role"
    )
    recognized_arguments = (*recognized.args.args, *recognized.args.kwonlyargs)
    role_arguments = (*role_check.args.args, *role_check.args.kwonlyargs)
    recognized_annotations = {
        argument.arg: ast.unparse(argument.annotation)
        for argument in recognized_arguments
        if argument.annotation is not None
    }
    role_annotations = {
        argument.arg: ast.unparse(argument.annotation)
        for argument in role_arguments
        if argument.annotation is not None
    }

    assert recognized_annotations["assignments"] == "NetlistPinNetIndex"
    assert recognized_annotations["dnp"] == "AbstractSet[str]"
    assert role_annotations["contacts"] == "Sequence[tuple[str, str]]"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_debug_connector_role_catalogs_are_read_only() -> None:
    module = HWREPO / "debug_connector_candidates.py"
    tree = ast.parse(module.read_text(encoding="utf-8"), filename=module.name)
    wrapped_constants = {
        node.target.id
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "MappingProxyType"
    }

    assert {"_ROLE_ALIASES", "_REQUIRED_ROLES"}.issubset(wrapped_constants)
