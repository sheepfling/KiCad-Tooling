"""Workflow guide reads and MCP resources have one capability owner."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]


def test_workflow_document_route_is_registered_by_its_capability_owner() -> None:
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    document_registration_calls = [
        node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "register_workflow_document_tools"
    ]
    assert len(document_registration_calls) == 1
    assert not {
        "document",
        "read_document",
        "resource_reader",
    } & {
        node.name
        for node in ast.walk(server_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    owner_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_workflow_documents.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
    owner_functions = {
        node.name: node for node in ast.walk(owner_tree) if isinstance(node, ast.FunctionDef)
    }
    assert "register_workflow_document_tools" in owner_functions

    registration = owner_functions["register_workflow_document_tools"]
    registration_names = {
        node.func.id
        for node in ast.walk(registration)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert {"document", "resource_reader"} <= registration_names
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "tool"
        for node in ast.walk(registration)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "resource"
        for node in ast.walk(registration)
    )

    document = owner_functions["document"]
    document_calls = {
        node.func.id
        for node in ast.walk(document)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert {"repo_path", "workflow_guide"} <= document_calls

    resource_reader = owner_functions["resource_reader"]
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "document"
        for node in ast.walk(resource_reader)
    )
