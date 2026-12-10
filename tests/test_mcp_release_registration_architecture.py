"""Release export and review handlers stay in the release MCP owner."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_HANDLERS = {
    "export_project": ("execution", ("workflow", "export_project")),
    "prepare_review": ("execution", ("workflow", "prepare_review")),
    "prepare_review_scope": ("execution", ("workflow", "prepare_review_scope")),
}


def _functions(tree: ast.AST) -> dict[str, ast.FunctionDef]:
    return {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}


def _tool_registrations(tree: ast.AST) -> dict[str, str]:
    registrations = {}
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Call)
            and isinstance(node.func.func, ast.Attribute)
            and isinstance(node.func.func.value, ast.Name)
            and node.func.func.value.id == "server"
            and node.func.func.attr == "tool"
            and node.args
            and isinstance(node.args[0], ast.Name)
        ):
            continue
        annotation = next(
            keyword.value for keyword in node.func.keywords if keyword.arg == "annotations"
        )
        assert isinstance(annotation, ast.Name)
        registrations[node.args[0].id] = annotation.id
    return registrations


def _guarded_by(node: ast.AST, tree: ast.AST, condition: str) -> bool:
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    current = node
    while current in parents:
        current = parents[current]
        if (
            isinstance(current, ast.If)
            and isinstance(current.test, ast.Name)
            and current.test.id == condition
        ):
            return True
    return False


def test_release_handlers_are_owned_and_delegate_through_the_shared_lock() -> None:
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    owner_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_release.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    owner_source = owner_path.read_text(encoding="utf-8")
    owner_tree = ast.parse(owner_source)
    server_functions = _functions(server_tree)
    owner_functions = _functions(owner_tree)

    assert len(owner_source.splitlines()) < 500
    assert not set(_HANDLERS) & server_functions.keys()
    assert set(_HANDLERS) <= owner_functions.keys()
    registrations = _tool_registrations(owner_tree)
    assert {name: registrations[name] for name in _HANDLERS} == {
        name: annotations for name, (annotations, _service) in _HANDLERS.items()
    }
    for name, (_annotations, expected_service) in _HANDLERS.items():
        handler = owner_functions[name]
        calls = {
            (node.func.value.id, node.func.attr)
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
        }
        assert expected_service in calls
        assert any(
            isinstance(node, ast.With)
            and any(
                isinstance(item.context_expr, ast.Call)
                and isinstance(item.context_expr.func, ast.Name)
                and item.context_expr.func.id == "service_operation"
                for item in node.items
            )
            for node in ast.walk(handler)
        ), name


def test_release_registration_keeps_nested_authority_and_3d_order() -> None:
    server_tree = ast.parse(
        (_REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py").read_text(encoding="utf-8")
    )
    target_names = {
        "register_project_export_tool",
        "register_3d_export_tool",
        "register_release_preparation_tools",
    }
    registrations = {
        node.func.id: node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in target_names
    }
    assert set(registrations) == target_names
    ordered = sorted(registrations.items(), key=lambda item: item[1].lineno)
    assert [name for name, _node in ordered] == [
        "register_project_export_tool",
        "register_3d_export_tool",
        "register_release_preparation_tools",
    ]
    for node in registrations.values():
        assert _guarded_by(node, server_tree, "allow_exports")
        assert _guarded_by(node, server_tree, "allow_checks")


def test_alphus_module_role_policy_forbids_release_handlers_in_composition_root() -> None:
    config = tomllib.loads((_REPOSITORY_ROOT / "quality-gates.toml").read_text())
    modules = config["checks"]["module_roles"]["modules"]
    boundary = next(
        item for item in modules if item["path"] == "kicad_tooling/hwrepo/mcp_server.py"
    )
    assert set(_HANDLERS) <= set(boundary["forbidden_definitions"])
