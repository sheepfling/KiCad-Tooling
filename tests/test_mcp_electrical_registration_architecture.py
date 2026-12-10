"""Electrical MCP registrations stay with their capability owner."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_TOOL_OWNERS = {
    "init_electrical": ("edit", ("electrical", "init_electrical")),
    "capture_electrical_inputs": (
        "create_only",
        ("electrical", "capture_electrical_inputs"),
    ),
    "export_electrical_charts": (
        "create_only",
        ("new_workflows", "export_electrical_charts"),
    ),
    "export_electrical_chart_suite": (
        "create_only",
        ("new_workflows", "export_electrical_chart_suite"),
    ),
    "analyze_electrical": ("execution", ("electrical", "analyze_electrical")),
    "check_electrical_scope": ("execution", ("electrical", "check_electrical_scope")),
}


def _function_nodes(tree: ast.AST) -> dict[str, ast.FunctionDef]:
    return {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}


def _registered_handlers(tree: ast.AST) -> dict[str, str]:
    registrations: dict[str, str] = {}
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


def _is_guarded_by(node: ast.AST, tree: ast.AST, condition: str) -> bool:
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


def test_electrical_handlers_register_through_the_capability_owner() -> None:
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    adapter_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_electrical_tools.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    adapter_source = adapter_path.read_text(encoding="utf-8")
    adapter_tree = ast.parse(adapter_source)
    server_functions = _function_nodes(server_tree)
    adapter_functions = _function_nodes(adapter_tree)

    assert len(adapter_source.splitlines()) < 500
    assert not set(_TOOL_OWNERS) & server_functions.keys()
    assert set(_TOOL_OWNERS) <= adapter_functions.keys()
    assert _registered_handlers(adapter_tree) == {
        name: annotations for name, (annotations, _service) in _TOOL_OWNERS.items()
    }

    for name, (_annotations, expected_service) in _TOOL_OWNERS.items():
        handler = adapter_functions[name]
        calls = {
            (call.func.value.id, call.func.attr)
            for call in ast.walk(handler)
            if isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and isinstance(call.func.value, ast.Name)
        }
        assert expected_service in calls
        assert any(
            isinstance(item, ast.With)
            and any(
                isinstance(context.context_expr, ast.Call)
                and isinstance(context.context_expr.func, ast.Name)
                and context.context_expr.func.id == "service_operation"
                for context in item.items
            )
            for item in ast.walk(handler)
        ), name

    assert not any(
        isinstance(node, ast.ImportFrom) and node.module == "mcp_server"
        for node in ast.walk(adapter_tree)
    )


def test_electrical_registration_keeps_host_gates_and_relative_order() -> None:
    server_tree = ast.parse(
        (_REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py").read_text(encoding="utf-8")
    )
    registration_names = {
        "register_electrical_setup_tool": "allow_edits",
        "register_electrical_receipt_tools": "allow_exports",
        "register_electrical_analysis_tools": "allow_checks",
    }
    registrations = {}
    for node in ast.walk(server_tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in registration_names
        ):
            registrations[node.func.id] = node
    assert set(registrations) == set(registration_names)
    for name, condition in registration_names.items():
        assert _is_guarded_by(registrations[name], server_tree, condition), name

    ordered = sorted(registrations.items(), key=lambda item: item[1].lineno)
    assert [name for name, _node in ordered] == list(registration_names)


def test_alphus_module_role_gate_forbids_electrical_handlers_in_composition_root() -> None:
    config = tomllib.loads((_REPOSITORY_ROOT / "quality-gates.toml").read_text())
    modules = config["checks"]["module_roles"]["modules"]
    server_boundary = next(
        item for item in modules if item["path"] == "kicad_tooling/hwrepo/mcp_server.py"
    )
    assert set(_TOOL_OWNERS) <= set(server_boundary["forbidden_definitions"])
