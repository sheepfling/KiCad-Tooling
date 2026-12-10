"""MCP environment and surface-readiness tools have capability-owned adapters."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_READINESS_TOOLS = {
    "register_surface_inspection_tool": (
        "mcp_surface_tools.py",
        "inspect_tool_surfaces",
        "inspect_surfaces",
    ),
    "register_doctor_tool": ("mcp_doctor_tools.py", "doctor", "inspect_environment"),
}


def _handler(owner: ast.FunctionDef, name: str) -> ast.FunctionDef:
    return next(
        node for node in ast.walk(owner) if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_readiness_tool_registration_stays_out_of_the_composition_root() -> None:
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    definitions = {
        node.name
        for node in ast.walk(server_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert definitions == {"create_server"}

    calls = {
        name: [
            node
            for node in ast.walk(server_tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == name
        ]
        for name in _READINESS_TOOLS
    }
    assert all(len(nodes) == 1 for nodes in calls.values())
    assert (
        calls["register_surface_inspection_tool"][0].lineno
        < calls["register_doctor_tool"][0].lineno
    )

    for register_name, (filename, handler_name, service_name) in _READINESS_TOOLS.items():
        owner_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo" / filename
        owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
        owner = next(
            node
            for node in ast.walk(owner_tree)
            if isinstance(node, ast.FunctionDef) and node.name == register_name
        )
        assert len(owner_path.read_text(encoding="utf-8").splitlines()) < 500
        handler = _handler(owner, handler_name)
        tool_registrations = [
            node
            for node in ast.walk(owner)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Call)
            and isinstance(node.func.func, ast.Attribute)
            and node.func.func.attr == "tool"
            and node.args
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == handler_name
        ]
        assert len(tool_registrations) == 1
        annotations = next(
            keyword.value
            for keyword in tool_registrations[0].func.keywords
            if keyword.arg == "annotations"
        )
        assert isinstance(annotations, ast.Name) and annotations.id == "read_only"
        assert service_name in {
            node.func.id
            for node in ast.walk(handler)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "service_operation"
            for node in ast.walk(handler)
        )


def test_surface_adapter_imports_the_inspection_service_at_module_scope() -> None:
    adapter_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_surface_tools.py"
    adapter_tree = ast.parse(adapter_path.read_text(encoding="utf-8"))
    imports = [
        alias
        for node in adapter_tree.body
        if isinstance(node, ast.ImportFrom) and node.module == "surface"
        for alias in node.names
        if alias.name == "inspect_tool_surfaces"
    ]
    assert len(imports) == 1
    assert imports[0].asname == "inspect_surfaces"

    registration = next(
        node
        for node in adapter_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "register_surface_inspection_tool"
    )
    assert not any(
        isinstance(node, ast.ImportFrom)
        and node.module == "surface"
        and any(alias.name == "inspect_tool_surfaces" for alias in node.names)
        for node in ast.walk(registration)
    )
