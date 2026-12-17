"""Keep project-kind policy guards free of repeated conditions."""

import ast
from collections import Counter

import pytest

from tests.lint_architecture_support import HWREPO

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint]


def _or_terms(node: ast.expr) -> list[str]:
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
        return [term for value in node.values for term in _or_terms(value)]
    return [ast.unparse(node)]


def test_project_policy_guards_do_not_repeat_conditions() -> None:
    tree = ast.parse((HWREPO / "project_models.py").read_text(encoding="utf-8"))
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef) or cls.name not in {
            "ProjectConfig",
            "ProjectTestContract",
        }:
            continue
        for node in ast.walk(cls):
            if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
                counts = Counter(_or_terms(node))
                duplicates = {term: count for term, count in counts.items() if count > 1}
                assert not duplicates, f"{cls.name}:{node.lineno}: {duplicates}"
