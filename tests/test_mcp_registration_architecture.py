"""MCP capability registration ownership and permission architecture."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]


def test_file_access_mcp_registration_is_owned_and_permission_gated() -> None:
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    server_calls = {
        node.func.id
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert "register_file_tools" in server_calls
    assert not {
        "list_artifacts",
        "read_artifact",
        "read_project_file",
        "preview_project_edit",
        "apply_project_edit",
    } & {
        node.name
        for node in ast.walk(server_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    adapter_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_file_tools.py"
    adapter_tree = ast.parse(adapter_path.read_text(encoding="utf-8"))
    handlers = {
        node.name: node
        for node in ast.walk(adapter_tree)
        if isinstance(node, ast.FunctionDef)
        and node.name
        in {
            "list_artifacts",
            "read_artifact",
            "read_project_file",
            "preview_project_edit",
            "apply_project_edit",
        }
    }
    assert set(handlers) == {
        "list_artifacts",
        "read_artifact",
        "read_project_file",
        "preview_project_edit",
        "apply_project_edit",
    }
    for name, handler in handlers.items():
        calls = {
            (node.func.value.id, node.func.attr)
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
        }
        assert any(
            isinstance(node.func, ast.Name) and node.func.id == "service_operation"
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
        ), name
        assert ("files", name) in calls

    parent = {
        child: node for node in ast.walk(adapter_tree) for child in ast.iter_child_nodes(node)
    }
    ancestor = parent[handlers["apply_project_edit"]]
    while not isinstance(ancestor, ast.If):
        ancestor = parent[ancestor]
    assert isinstance(ancestor.test, ast.Name) and ancestor.test.id == "allow_edits"


def test_planning_mcp_registration_is_owned() -> None:
    names = {"plan_impact", "inspect_sourcing_snapshot"}
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    server_calls = {
        node.func.id
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert "register_planning_tools" in server_calls
    assert not names & {
        node.name
        for node in ast.walk(server_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    adapter_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_planning_tools.py"
    adapter_tree = ast.parse(adapter_path.read_text(encoding="utf-8"))
    handlers = {
        node.name: node
        for node in ast.walk(adapter_tree)
        if isinstance(node, ast.FunctionDef) and node.name in names
    }
    assert set(handlers) == names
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
    assert registrations == {name: "read_only" for name in names}
    for name, handler in handlers.items():
        calls = {
            (node.func.value.id, node.func.attr)
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
        }
        assert ("planning", name) in calls
        assert any(
            isinstance(node.func, ast.Name) and node.func.id == "service_operation"
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
        )


def test_3d_mcp_registration_owns_each_permissioned_route() -> None:
    names = {
        "init_model_map",
        "inspect_3d_models",
        "preview_model_population",
        "apply_model_population",
        "export_3d",
    }
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    server_source = server_path.read_text(encoding="utf-8")
    server_tree = ast.parse(server_source)
    server_functions = {
        node.name
        for node in ast.walk(server_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert not names & server_functions
    registration_calls = {
        node.func.id: node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id.startswith("register_")
    }
    assert {
        "register_model_map_draft_tool",
        "register_3d_model_review_tools",
        "register_model_population_apply_tool",
        "register_3d_export_tool",
    } <= registration_calls.keys()
    assert (
        registration_calls["register_planning_tools"].lineno
        < registration_calls["register_model_map_draft_tool"].lineno
    )
    assert (
        registration_calls["register_design_lint_tools"].lineno
        < registration_calls["register_3d_model_review_tools"].lineno
    )
    assert registration_calls["register_3d_model_review_tools"].lineno < next(
        node.lineno
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "register_release_tools"
    )

    adapter_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_3d_tools.py"
    adapter_source = adapter_path.read_text(encoding="utf-8")
    adapter_tree = ast.parse(adapter_source)
    assert len(adapter_source.splitlines()) < 500
    handlers = {
        node.name: node
        for node in ast.walk(adapter_tree)
        if isinstance(node, ast.FunctionDef) and node.name in names
    }
    assert set(handlers) == names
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
        "init_model_map": "create_only",
        "inspect_3d_models": "read_only",
        "preview_model_population": "create_only",
        "apply_model_population": "edit",
        "export_3d": "execution",
    }

    expected_calls = {
        "init_model_map": {("planning", "init_model_map")},
        "inspect_3d_models": {("workflow_3d", "inspect_3d_models")},
        "preview_model_population": {("workflow_3d", "preview_model_population")},
        "apply_model_population": {("workflow_3d", "apply_model_population")},
        "export_3d": {("workflow_3d", "export_3d")},
    }
    for name, handler in handlers.items():
        calls = {
            (node.func.value.id, node.func.attr)
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
        }
        assert expected_calls[name] <= calls
        assert any(
            isinstance(node.func, ast.Name) and node.func.id == "service_operation"
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
        ), name

    parents = {
        child: node for node in ast.walk(server_tree) for child in ast.iter_child_nodes(node)
    }
    apply_registration = registration_calls["register_model_population_apply_tool"]
    ancestor = parents[apply_registration]
    while not isinstance(ancestor, ast.If):
        ancestor = parents[ancestor]
    assert isinstance(ancestor.test, ast.Name) and ancestor.test.id == "allow_edits"

    export_registration = registration_calls["register_3d_export_tool"]
    gate_names = set()
    ancestor = parents[export_registration]
    while ancestor is not server_tree:
        if isinstance(ancestor, ast.If) and isinstance(ancestor.test, ast.Name):
            gate_names.add(ancestor.test.id)
        ancestor = parents[ancestor]
    assert {"allow_exports", "allow_checks"} <= gate_names


def test_import_mcp_registration_preserves_source_scope_and_write_gate() -> None:
    names = {
        "preview_import",
        "scan_imports",
        "diagnose_import",
        "import_project",
    }
    root_handlers = names | {
        "rescue_project",
        "new_project",
    }
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    registration_calls = {
        node.func.id: node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id
        in {
            "register_import_triage_tools",
            "register_file_tools",
            "register_project_recovery_tool",
            "register_project_scaffold_tool",
            "register_project_import_tool",
        }
    }
    assert set(registration_calls) == {
        "register_import_triage_tools",
        "register_file_tools",
        "register_project_recovery_tool",
        "register_project_scaffold_tool",
        "register_project_import_tool",
    }
    assert not root_handlers & {
        node.name
        for node in ast.walk(server_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert (
        registration_calls["register_import_triage_tools"].lineno
        < registration_calls["register_project_recovery_tool"].lineno
        < registration_calls["register_file_tools"].lineno
    )
    assert (
        registration_calls["register_project_scaffold_tool"].lineno
        < registration_calls["register_project_import_tool"].lineno
    )
    for name in ("register_import_triage_tools", "register_project_import_tool"):
        call = registration_calls[name]
        assert isinstance(call.args[0], ast.Name) and call.args[0].id == "server"
        assert isinstance(call.args[1], ast.Name) and call.args[1].id == "root"
        assert isinstance(call.args[2], ast.Name) and call.args[2].id == "operation"
        assert isinstance(call.args[-1], ast.Name) and call.args[-1].id == "permitted_sources"
    triage_call = registration_calls["register_import_triage_tools"]
    assert isinstance(triage_call.args[3], ast.Name) and triage_call.args[3].id == "READ_ONLY"
    assert isinstance(triage_call.args[4], ast.Name) and triage_call.args[4].id == "CREATE_ONLY"
    project_import_call = registration_calls["register_project_import_tool"]
    assert isinstance(project_import_call.args[3], ast.Name)
    assert project_import_call.args[3].id == "CREATE_ONLY"

    for name in ("register_project_recovery_tool", "register_project_scaffold_tool"):
        call = registration_calls[name]
        assert len(call.args) == 4
        assert isinstance(call.args[0], ast.Name) and call.args[0].id == "server"
        assert isinstance(call.args[1], ast.Name) and call.args[1].id == "root"
        assert isinstance(call.args[2], ast.Name) and call.args[2].id == "operation"
        assert isinstance(call.args[3], ast.Name) and call.args[3].id == "CREATE_ONLY"

    parents = {
        child: node for node in ast.walk(server_tree) for child in ast.iter_child_nodes(node)
    }
    ancestor = parents[registration_calls["register_project_import_tool"]]
    while not isinstance(ancestor, ast.If):
        ancestor = parents[ancestor]
    assert isinstance(ancestor.test, ast.Name) and ancestor.test.id == "allow_writes"

    adapter_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_import_tools.py"
    adapter_tree = ast.parse(adapter_path.read_text(encoding="utf-8"))
    assert len(adapter_path.read_text(encoding="utf-8").splitlines()) < 500
    handlers = {
        node.name: node
        for node in ast.walk(adapter_tree)
        if isinstance(node, ast.FunctionDef) and node.name in names
    }
    assert set(handlers) == names
    registrations = {}
    for node in ast.walk(adapter_tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Call)
            and isinstance(node.func.func, ast.Attribute)
            and node.func.func.attr == "tool"
            and node.args
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id in names
        ):
            annotation = next(
                keyword.value for keyword in node.func.keywords if keyword.arg == "annotations"
            )
            registrations[node.args[0].id] = annotation.id
    assert registrations == {
        "preview_import": "read_only",
        "scan_imports": "read_only",
        "diagnose_import": "create_only",
        "import_project": "create_only",
    }

    expected_service_calls = {
        "preview_import": {("importing", "import_project")},
        "scan_imports": {("import_inventory", "scan_imports")},
        "diagnose_import": {("workflow", "diagnose_import")},
        "import_project": {
            ("import_review", "apply_reviewed_import"),
            ("importing", "import_project"),
        },
    }
    for name, handler in handlers.items():
        calls = {
            (
                node.func.value.id,
                node.func.attr,
            )
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
        }
        assert expected_service_calls[name] <= calls
        if name == "scan_imports":
            assert "repo_path" in {
                node.func.id
                for node in ast.walk(handler)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            }
        assert any(
            isinstance(node.func, ast.Name) and node.func.id == "import_path"
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
        ), name
        assert any(
            isinstance(node.func, ast.Name) and node.func.id == "service_operation"
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
        ), name


def test_design_lint_mcp_registration_owns_read_only_review_route() -> None:
    names = {
        "inspect_design_lint",
        "reconcile_design_lint",
        "reconcile_design_lint_with_current_report",
        "list_design_lint_rules",
    }
    server_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_server.py"
    server_tree = ast.parse(server_path.read_text(encoding="utf-8"))
    registration = next(
        node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "register_design_lint_tools"
    )
    assert not names & {
        node.name
        for node in ast.walk(server_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert isinstance(registration.args[0], ast.Name) and registration.args[0].id == "server"
    assert isinstance(registration.args[1], ast.Name) and registration.args[1].id == "root"
    assert isinstance(registration.args[2], ast.Name) and registration.args[2].id == "operation"
    assert isinstance(registration.args[3], ast.Name) and registration.args[3].id == "READ_ONLY"
    contract_registration = next(
        node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "register_contract_inspection_tool"
    )
    three_d_registration = next(
        node
        for node in ast.walk(server_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "register_3d_model_review_tools"
    )
    assert contract_registration.lineno < registration.lineno < three_d_registration.lineno

    adapter_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/mcp_design_lint_tools.py"
    adapter_source = adapter_path.read_text(encoding="utf-8")
    adapter_tree = ast.parse(adapter_source)
    assert len(adapter_source.splitlines()) < 500
    handlers = {
        node.name: node
        for node in ast.walk(adapter_tree)
        if isinstance(node, ast.FunctionDef) and node.name in names
    }
    assert set(handlers) == names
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
    assert registrations == {name: "read_only" for name in names}

    expected_calls = {
        "inspect_design_lint": {("workflow", "inspect_design_lint")},
        "reconcile_design_lint": {("workflow", "reconcile_design_lint")},
        "reconcile_design_lint_with_current_report": {
            ("workflow", "reconcile_design_lint_with_current_report")
        },
        "list_design_lint_rules": {("catalog_workflow", "list_design_lint_rules")},
    }
    for name, handler in handlers.items():
        calls = {
            (node.func.value.id, node.func.attr)
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
        }
        assert expected_calls[name] <= calls
        assert any(
            isinstance(node.func, ast.Name) and node.func.id == "service_operation"
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
        ), name
        if name != "list_design_lint_rules":
            assert any(
                isinstance(node, ast.Name) and node.id == "root" for node in ast.walk(handler)
            ), name
