"""Guard parts, CAD, and supplier capability owners at the MCP boundary."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture
ROOT = Path(__file__).parents[1]
SERVER_PATH = ROOT / "kicad_tooling/hwrepo/mcp_server.py"

HANDLER_OWNERS = {
    "mcp_parts_tools.py": {
        "save_parts_preferences",
        "prepare_parts",
        "prepare_part_picker",
        "preview_part_selection",
        "preview_model_sync",
        "apply_part_selection",
    },
    "mcp_cad_tools.py": {
        "preview_auto_cad",
        "source_cad",
        "preview_cad_import",
        "check_step_alignment",
        "apply_auto_cad",
        "apply_cad_import",
    },
    "mcp_supplier_tools.py": {
        "prepare_supplier_handoff",
        "submit_supplier_handoff",
    },
}

SERVICE_CALLS = {
    "save_parts_preferences": ("parts", "save_parts_preferences"),
    "prepare_parts": ("parts", "prepare_parts"),
    "prepare_part_picker": ("part_workflow", "prepare_part_picker"),
    "preview_part_selection": ("part_workflow", "preview_part_selection"),
    "preview_model_sync": ("part_workflow", "preview_model_sync"),
    "apply_part_selection": ("part_workflow", "apply_part_selection"),
    "preview_auto_cad": ("part_workflow", "preview_auto_cad"),
    "source_cad": ("cad_workflow", "source_cad"),
    "preview_cad_import": ("cad_workflow", "preview_cad_import"),
    "check_step_alignment": ("cad_workflow", "check_step_alignment"),
    "apply_auto_cad": ("part_workflow", "apply_auto_cad"),
    "apply_cad_import": ("cad_workflow", "apply_cad_import"),
    "prepare_supplier_handoff": ("part_workflow", "prepare_supplier_handoff"),
    "submit_supplier_handoff": ("part_workflow", "submit_supplier_handoff"),
}

REGISTRATION_ORDER = (
    "register_purchasing_preference_tool",
    "register_parts_preparation_tool",
    "register_part_selection_review_tools",
    "register_cad_review_tools",
    "register_supplier_handoff_prepare_tool",
    "register_part_selection_apply_tool",
    "register_cad_apply_tools",
    "register_supplier_handoff_submission_tool",
)


def _registered_annotations(tree: ast.Module) -> dict[str, str]:
    registrations = {}
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Call)
            and isinstance(node.func.func, ast.Attribute)
            and node.func.func.attr == "tool"
            and node.args
            and isinstance(node.args[0], ast.Name)
        ):
            continue
        annotation = next(
            keyword.value for keyword in node.func.keywords if keyword.arg == "annotations"
        )
        registrations[node.args[0].id] = ast.unparse(annotation)
    return registrations


def test_parts_cad_and_supplier_routes_have_distinct_capability_owners() -> None:
    server_source = SERVER_PATH.read_text(encoding="utf-8")
    server_tree = ast.parse(server_source)
    server_handlers = {
        node.name
        for node in ast.walk(server_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    routed_handlers = set(SERVICE_CALLS)
    assert not routed_handlers & server_handlers

    observed_handlers: dict[str, str] = {}
    expected_annotations = {
        "save_parts_preferences": "edit",
        "prepare_parts": "execution if allow_checks else create_only",
        "prepare_part_picker": "execution if allow_checks else create_only",
        "preview_part_selection": "create_only",
        "preview_model_sync": "create_only",
        "apply_part_selection": "edit",
        "preview_auto_cad": "execution if allow_downloads else create_only",
        "source_cad": "execution if allow_downloads else create_only",
        "preview_cad_import": "create_only",
        "check_step_alignment": "execution",
        "apply_auto_cad": "execution if allow_downloads else edit",
        "apply_cad_import": "edit",
        "prepare_supplier_handoff": "create_only",
        "submit_supplier_handoff": "execution",
    }

    for filename, expected in HANDLER_OWNERS.items():
        path = ROOT / "kicad_tooling/hwrepo" / filename
        source = path.read_text(encoding="utf-8")
        assert len(source.splitlines()) < 500, filename
        tree = ast.parse(source)
        functions = {
            node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
        }
        actual = expected & functions.keys()
        assert actual == expected, filename
        observed_handlers.update({name: filename for name in actual})

        annotations = _registered_annotations(tree)
        assert {name: annotations[name] for name in expected} == {
            name: expected_annotations[name] for name in expected
        }

        for name in expected:
            handler = functions[name]
            method_owner, method = SERVICE_CALLS[name]
            delegated = {
                (call.func.value.id, call.func.attr)
                for call in ast.walk(handler)
                if isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and isinstance(call.func.value, ast.Name)
            }
            assert (method_owner, method) in delegated, name
            assert any(
                isinstance(call.func, ast.Name) and call.func.id == "service_operation"
                for call in ast.walk(handler)
                if isinstance(call, ast.Call)
            ), name
            service_call = next(
                call
                for call in ast.walk(handler)
                if isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and isinstance(call.func.value, ast.Name)
                and (call.func.value.id, call.func.attr) == (method_owner, method)
            )
            assert service_call.args and isinstance(service_call.args[0], ast.Name)
            assert service_call.args[0].id == "root"

    assert set(observed_handlers) == routed_handlers

    parent = {child: node for node in ast.walk(server_tree) for child in ast.iter_child_nodes(node)}
    calls = {
        node.func.id: node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in REGISTRATION_ORDER
    }
    assert tuple(name for name, _ in sorted(calls.items(), key=lambda item: item[1].lineno)) == (
        REGISTRATION_ORDER
    )
    expected_gates = {
        "register_purchasing_preference_tool": "allow_edits",
        "register_parts_preparation_tool": "allow_exports",
        "register_part_selection_review_tools": "allow_exports",
        "register_cad_review_tools": "allow_exports",
        "register_supplier_handoff_prepare_tool": "allow_exports",
        "register_part_selection_apply_tool": "allow_edits",
        "register_cad_apply_tools": "allow_edits",
        "register_supplier_handoff_submission_tool": "allow_supplier_submissions",
    }
    for name, call in calls.items():
        ancestor = parent[call]
        while not isinstance(ancestor, ast.If):
            ancestor = parent[ancestor]
        assert isinstance(ancestor.test, ast.Name)
        assert ancestor.test.id == expected_gates[name]
