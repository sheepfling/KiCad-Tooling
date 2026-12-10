"""MCP ownership and permission architecture for project verification."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_VERIFICATION_TOOLS = {
    "check_native_scope",
    "check_project",
    "diagnose_project",
    "capture_contract",
    "check_scope",
    "inspect_contract",
    "export_review_overview",
}


def test_verification_registration_is_owned_and_permission_gated() -> None:
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    server_definitions = {
        node.name
        for node in ast.walk(server_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert not _VERIFICATION_TOOLS & server_definitions

    registration_calls = {
        node.func.id: node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id
        in {
            "register_contract_inspection_tool",
            "register_project_verification_tools",
            "register_review_overview_tool",
        }
    }
    assert set(registration_calls) == {
        "register_contract_inspection_tool",
        "register_project_verification_tools",
        "register_review_overview_tool",
    }
    inspection = registration_calls["register_contract_inspection_tool"]
    checks = registration_calls["register_project_verification_tools"]
    overview = registration_calls["register_review_overview_tool"]
    assert isinstance(inspection.args[0], ast.Name) and inspection.args[0].id == "server"
    assert isinstance(inspection.args[1], ast.Name) and inspection.args[1].id == "root"
    assert isinstance(inspection.args[2], ast.Name) and inspection.args[2].id == "operation"
    assert isinstance(inspection.args[3], ast.Name) and inspection.args[3].id == "READ_ONLY"
    assert isinstance(checks.args[0], ast.Name) and checks.args[0].id == "server"
    assert isinstance(checks.args[1], ast.Name) and checks.args[1].id == "root"
    assert isinstance(checks.args[2], ast.Name) and checks.args[2].id == "operation"
    assert isinstance(checks.args[3], ast.Name) and checks.args[3].id == "EXECUTION"
    assert isinstance(overview.args[0], ast.Name) and overview.args[0].id == "server"
    assert isinstance(overview.args[1], ast.Name) and overview.args[1].id == "root"
    assert isinstance(overview.args[2], ast.Name) and overview.args[2].id == "operation"
    assert isinstance(overview.args[3], ast.Name) and overview.args[3].id == "CREATE_ONLY"

    parents = {
        child: node for node in ast.walk(server_tree) for child in ast.iter_child_nodes(node)
    }
    ancestor = parents[checks]
    while not isinstance(ancestor, ast.If):
        ancestor = parents[ancestor]
    assert isinstance(ancestor.test, ast.Name) and ancestor.test.id == "allow_checks"

    adapter_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_verification_tools.py"
    adapter_source = adapter_path.read_text(encoding="utf-8")
    adapter_tree = ast.parse(adapter_source)
    assert len(adapter_source.splitlines()) < 500
    handlers = {
        node.name: node
        for node in ast.walk(adapter_tree)
        if isinstance(node, ast.FunctionDef) and node.name in _VERIFICATION_TOOLS
    }
    assert set(handlers) == _VERIFICATION_TOOLS

    registrations = {}
    for node in ast.walk(adapter_tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Call)
            and isinstance(node.func.func, ast.Attribute)
            and node.func.func.attr == "tool"
            and node.args
            and isinstance(node.args[0], ast.Name)
        ):
            annotation = next(
                keyword.value for keyword in node.func.keywords if keyword.arg == "annotations"
            )
            registrations[node.args[0].id] = annotation.id
    assert registrations == {
        "check_native_scope": "execution",
        "check_project": "execution",
        "diagnose_project": "execution",
        "capture_contract": "execution",
        "check_scope": "execution",
        "inspect_contract": "read_only",
        "export_review_overview": "create_only",
    }

    expected_calls = {
        "check_native_scope": {("checks", "check_native_scope")},
        "check_project": {("verify_request", None)},
        "diagnose_project": {("workflow", "diagnose_project")},
        "capture_contract": {("workflow", "capture_contract")},
        "check_scope": {("workflow", "check_scope")},
        "inspect_contract": {("workflow", "inspect_contract")},
        "export_review_overview": {
            ("build_review_overview", None),
            ("workflow", "fresh_output"),
        },
    }
    for name, handler in handlers.items():
        calls = set()
        for node in ast.walk(handler):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name):
                calls.add((node.func.id, None))
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                calls.add((node.func.value.id, node.func.attr))
        assert expected_calls[name] <= calls
        assert ("service_operation", None) in calls

    check_handlers = (
        "check_native_scope",
        "check_project",
        "diagnose_project",
        "capture_contract",
        "check_scope",
    )
    assert [handlers[name].lineno for name in check_handlers] == sorted(
        handlers[name].lineno for name in check_handlers
    )
    assert ("repo_path", None) in {
        (node.func.id, None)
        for node in ast.walk(handlers["check_project"])
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
