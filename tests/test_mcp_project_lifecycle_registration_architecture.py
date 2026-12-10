"""Project lifecycle MCP handlers remain in a capability-owned adapter."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_HANDLERS = {
    "rescue_project": "create_only",
    "new_project": "create_only",
}
_SERVICE_CALLS = {
    "rescue_project": ("attribute", "workflow", "rescue_project"),
    "new_project": ("name", "scaffold_project"),
}


def _functions(tree: ast.AST) -> dict[str, ast.FunctionDef]:
    return {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}


def _registrations(tree: ast.AST) -> dict[str, str]:
    result = {}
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
        result[node.args[0].id] = annotation.id
    return result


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


def test_project_lifecycle_handlers_use_the_owned_registration_adapter() -> None:
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    owner_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_project_lifecycle_tools.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    owner_source = owner_path.read_text(encoding="utf-8")
    owner_tree = ast.parse(owner_source)
    server_functions = _functions(server_tree)
    owner_functions = _functions(owner_tree)

    assert len(owner_source.splitlines()) < 500
    assert not set(_HANDLERS) & server_functions.keys()
    assert set(_HANDLERS) <= owner_functions.keys()
    assert _registrations(owner_tree) == _HANDLERS

    for name, handler in ((name, owner_functions[name]) for name in _HANDLERS):
        service_calls = set()
        for node in ast.walk(handler):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                service_calls.add(("attribute", node.func.value.id, node.func.attr))
            elif isinstance(node.func, ast.Name):
                service_calls.add(("name", node.func.id))
        assert _SERVICE_CALLS[name] in service_calls
        assert any(
            isinstance(node, ast.With)
            and any(
                isinstance(item.context_expr, ast.Call)
                and isinstance(item.context_expr.func, ast.Name)
                and item.context_expr.func.id == "service_operation"
                for item in node.items
            )
            for node in ast.walk(owner_functions[name])
        ), name


def test_lifecycle_registration_preserves_recovery_and_write_gate_order() -> None:
    server_tree = ast.parse(
        (_REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py").read_text(encoding="utf-8")
    )
    calls = {
        node.func.id: node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id
        in {
            "register_import_triage_tools",
            "register_project_recovery_tool",
            "register_file_tools",
            "register_project_scaffold_tool",
            "register_project_import_tool",
        }
    }
    assert set(calls) == {
        "register_import_triage_tools",
        "register_project_recovery_tool",
        "register_file_tools",
        "register_project_scaffold_tool",
        "register_project_import_tool",
    }
    assert (
        calls["register_import_triage_tools"].lineno
        < calls["register_project_recovery_tool"].lineno
        < calls["register_file_tools"].lineno
    )
    assert (
        calls["register_project_scaffold_tool"].lineno
        < calls["register_project_import_tool"].lineno
    )
    assert _guarded_by(calls["register_project_scaffold_tool"], server_tree, "allow_writes")
    assert not _guarded_by(calls["register_project_recovery_tool"], server_tree, "allow_writes")


def test_alphus_module_role_policy_forbids_lifecycle_handlers_in_composition_root() -> None:
    config = tomllib.loads((_REPOSITORY_ROOT / "quality-gates.toml").read_text())
    modules = config["checks"]["module_roles"]["modules"]
    boundary = next(
        item for item in modules if item["path"] == "kicad_tooling/hwrepo/mcp_server.py"
    )
    assert set(_HANDLERS) <= set(boundary["forbidden_definitions"])
