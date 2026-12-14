"""Guard the named transformer source records and candidate projection owner."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
]


def test_transformer_source_and_evidence_owners_stay_focused() -> None:
    model = HWREPO / "design_lint_component_transformer_models.py"
    evidence = HWREPO / "design_lint_component_transformer_candidate_evidence.py"

    assert line_count(model) < IMPLEMENTATION_MAX_LINES
    assert line_count(evidence) < IMPLEMENTATION_MAX_LINES
    model_tree = ast.parse(model.read_text(encoding="utf-8"), filename=model.name)
    evidence_tree = ast.parse(evidence.read_text(encoding="utf-8"), filename=evidence.name)
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "TransformerWindingPinGroup"
        for node in model_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "TransformerPinNetAssignment"
        for node in model_tree.body
    )
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_transformer_evidence"
        for node in evidence_tree.body
    )


def test_transformer_predicates_route_through_source_bound_candidates() -> None:
    path = HWREPO / "design_lint_component_transformers.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name
        in {
            "transformer_winding_same_net_candidates",
            "transformer_winding_groups_share_net_candidates",
        }
    }

    assert len(functions) == 2
    for function in functions.values():
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "TransformerCandidate"
            and node.func.attr == "from_source_evidence"
            for node in ast.walk(function)
        )
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
        )


@pytest.mark.rule_gate_integrity
def test_mapped_transformer_owners_stay_theme_scoped_and_source_bound() -> None:
    owner = HWREPO / "component_transformer_winding_map.py"
    evidence = HWREPO / "design_lint_component_transformer_map_candidate_evidence.py"
    tests = HWREPO.parent.parent / "tests/test_transformer_winding_map.py"

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(evidence) < IMPLEMENTATION_MAX_LINES
    assert line_count(tests) < IMPLEMENTATION_MAX_LINES
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert "transformer_winding_map_mismatch_candidates" in functions
    assert "mapped_transformer_winding_groups_share_net_candidates" in functions
    assert "evaluate_transformer_winding_map_entry" in functions

    evidence_tree = ast.parse(evidence.read_text(encoding="utf-8"), filename=evidence.name)
    evidence_classes = {node.name for node in evidence_tree.body if isinstance(node, ast.ClassDef)}
    assert "TransformerWindingMapFindingEvidence" in evidence_classes
    assert "TransformerWindingMapCandidate" in evidence_classes
