"""Generation, review and foreign-board MCP registration ownership."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_ROUTES = {
    "generate_views": (
        "mcp_generation_tools.py",
        "create_only",
        ("workflow", "generate_views"),
    ),
    "export_review_overview": (
        "mcp_verification_tools.py",
        "create_only",
        ("build_review_overview",),
    ),
    "convert_pcb": (
        "mcp_import_tools.py",
        "execution",
        ("conversion", "convert_pcb"),
    ),
}
_REGISTRATION_OWNERS = {
    "register_generate_views_tool",
    "register_review_overview_tool",
    "register_foreign_pcb_conversion_tool",
}


def _tree(relative_path: str) -> ast.Module:
    source = (_REPOSITORY_ROOT / relative_path).read_text(encoding="utf-8")
    return ast.parse(source)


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


def test_generation_review_and_conversion_handlers_have_capability_owners() -> None:
    server_tree = _tree("kicad_tooling/hwrepo/mcp_server.py")
    server_functions = _functions(server_tree)
    server_calls = {
        node.func.id: node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _REGISTRATION_OWNERS
    }
    assert not set(_ROUTES) & server_functions.keys()
    assert set(server_calls) == _REGISTRATION_OWNERS

    for handler_name, (owner_filename, annotation, expected_service) in _ROUTES.items():
        owner_path = f"kicad_tooling/hwrepo/{owner_filename}"
        source = (_REPOSITORY_ROOT / owner_path).read_text(encoding="utf-8")
        owner_tree = ast.parse(source)
        assert len(source.splitlines()) < 500
        handler = _functions(owner_tree)[handler_name]
        assert _registrations(owner_tree)[handler_name] == annotation

        calls = set()
        for node in ast.walk(handler):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name):
                calls.add((node.func.id,))
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                calls.add((node.func.value.id, node.func.attr))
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
        ), handler_name

    conversion = _functions(_tree("kicad_tooling/hwrepo/mcp_import_tools.py"))["convert_pcb"]
    import_roots = next(
        keyword.value
        for node in ast.walk(conversion)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "convert_pcb"
        for keyword in node.keywords
        if keyword.arg == "import_roots"
    )
    assert isinstance(import_roots, ast.Name) and import_roots.id == "permitted_sources"


def test_registration_preserves_authority_gates_and_neighbor_order() -> None:
    tree = _tree("kicad_tooling/hwrepo/mcp_server.py")
    registrations = {
        node.func.id: node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _REGISTRATION_OWNERS
    }
    assert _guarded_by(registrations["register_generate_views_tool"], tree, "allow_exports")
    assert _guarded_by(registrations["register_review_overview_tool"], tree, "allow_exports")
    conversion = registrations["register_foreign_pcb_conversion_tool"]
    assert _guarded_by(conversion, tree, "allow_checks")
    assert _guarded_by(conversion, tree, "allow_exports")

    calls = {
        node.func.id: node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id
        in {
            "register_generate_views_tool",
            "register_review_overview_tool",
            "register_electrical_receipt_tools",
            "register_visualization_export_tools",
            "register_electrical_analysis_tools",
            "register_foreign_pcb_conversion_tool",
            "register_part_selection_review_tools",
        }
    }
    assert (
        calls["register_generate_views_tool"].lineno
        < calls["register_review_overview_tool"].lineno
        < calls["register_electrical_receipt_tools"].lineno
        < calls["register_visualization_export_tools"].lineno
    )
    assert (
        calls["register_electrical_analysis_tools"].lineno
        < calls["register_foreign_pcb_conversion_tool"].lineno
        < calls["register_part_selection_review_tools"].lineno
    )


def test_alphus_module_role_policy_forbids_inline_capability_handlers() -> None:
    config = tomllib.loads((_REPOSITORY_ROOT / "quality-gates.toml").read_text())
    modules = config["checks"]["module_roles"]["modules"]
    boundary = next(
        item for item in modules if item["path"] == "kicad_tooling/hwrepo/mcp_server.py"
    )
    assert set(_ROUTES) <= set(boundary["forbidden_definitions"])
