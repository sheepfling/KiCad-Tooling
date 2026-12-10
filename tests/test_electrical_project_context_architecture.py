"""Keep authored electrical project context in its domain owner."""

from __future__ import annotations

import ast
from dataclasses import fields
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.electrical_project_context import (
    ElectricalProjectContext,
    resolve_electrical_project_context,
)
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = pytest.mark.architecture

_ROUTE_CONSUMERS = (
    "kicad_tooling/hwrepo/contract_coach.py",
    "kicad_tooling/hwrepo/part_picker.py",
    "kicad_tooling/hwrepo/parts_assistant.py",
    "kicad_tooling/hwrepo/parts_workflow.py",
    "kicad_tooling/hwrepo/supplier_handoff.py",
)


def _imports(path: Path) -> tuple[ast.ImportFrom, ...]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return tuple(node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom))


def test_named_context_contract_has_one_bounded_owner() -> None:
    owner = REPO_ROOT / "kicad_tooling/hwrepo/electrical_project_context.py"
    fields_by_name = tuple(item.name for item in fields(ElectricalProjectContext))
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"))
    definition = next(
        node
        for node in owner_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ElectricalProjectContext"
    )
    frozen_dataclass = any(
        isinstance(decorator, ast.Call)
        and ast.unparse(decorator.func) == "dataclass"
        and any(
            keyword.arg == "frozen"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value is True
            for keyword in decorator.keywords
        )
        for decorator in definition.decorator_list
    )

    assert fields_by_name == ("project_config", "authored_contract", "source_hashes")
    assert ElectricalProjectContext.__module__ == (
        "kicad_tooling.hwrepo.electrical_project_context"
    )
    assert get_type_hints(resolve_electrical_project_context)["return"] is ElectricalProjectContext
    assert frozen_dataclass
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES


def test_internal_consumers_import_the_context_owner_directly() -> None:
    for relative_path in _ROUTE_CONSUMERS:
        path = REPO_ROOT / relative_path
        imports = _imports(path)
        owner_imports = [
            node
            for node in imports
            if node.module is not None and node.module.endswith("electrical_project_context")
        ]
        assert any(
            alias.name == "resolve_electrical_project_context"
            for node in owner_imports
            for alias in node.names
        ), relative_path
        assert not any(
            node.module is not None
            and node.module.endswith("contract_coach")
            and any(alias.name == "project_context" for alias in node.names)
            for node in imports
        ), relative_path


def test_production_tree_has_no_contract_coach_project_context_route() -> None:
    production = REPO_ROOT / "kicad_tooling"
    violations: list[str] = []
    for path in production.rglob("*.py"):
        for node in _imports(path):
            if (
                node.module is not None
                and node.module.endswith("contract_coach")
                and any(alias.name == "project_context" for alias in node.names)
            ):
                violations.append(path.relative_to(REPO_ROOT).as_posix())
    assert not violations
