"""Guard the final retained electrical evidence freshness route."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

OWNER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence_closeout.py"
VERIFIER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence.py"


def test_closeout_owns_the_typed_rechecks() -> None:
    owner = ast.parse(OWNER.read_text(), filename=str(OWNER))
    definitions = {
        node.name
        for node in owner.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    assert line_count(OWNER) < IMPLEMENTATION_MAX_LINES
    assert definitions == {
        "verify_retained_electrical_source_identities",
        "verify_retained_electrical_evidence_closeout",
    }
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("electrical_artifact_access")
        and any(item.name == "verify_electrical_artifact_inventory" for item in node.names)
        for node in owner.body
    )


def test_closeout_rechecks_source_identities_after_artifact_inventory_before_report() -> None:
    tree = ast.parse(OWNER.read_text(), filename=str(OWNER))
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "verify_retained_electrical_evidence_closeout"
    )

    def call_name(node: ast.Call) -> str:
        if isinstance(node.func, ast.Name):
            return node.func.id
        assert isinstance(node.func, ast.Attribute)
        return node.func.attr

    stages = [
        call_name(statement.value)
        for statement in function.body
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)
    ]
    assert stages == [
        "verify_retained_electrical_source_identities",
        "verify_electrical_artifact_inventory",
        "verify_retained_electrical_source_identities",
        "evidence_path",
    ]
    final_call = function.body[-1]
    assert isinstance(final_call, ast.Expr) and isinstance(final_call.value, ast.Call)
    assert call_name(final_call.value) == "evidence_path"
    assert isinstance(final_call.value.args[1], ast.Name)
    assert final_call.value.args[1].id == "report_reference"

    source_check = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "verify_retained_electrical_source_identities"
    )
    source_stages: list[str] = []
    for statement in source_check.body:
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
            source_stages.append(call_name(statement.value))
        elif isinstance(statement, ast.If):
            source_stages.append("native_netlist_evidence_matches")
    assert source_stages == [
        "require_current",
        "native_netlist_evidence_matches",
        "bind_electrical_inputs",
    ]


def test_verifier_delegates_its_final_freshness_checks_to_closeout_owner() -> None:
    tree = ast.parse(VERIFIER.read_text(), filename=str(VERIFIER))
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "verify_electrical"
    )
    calls = [
        item
        for item in ast.walk(function)
        if isinstance(item, ast.Call)
        and isinstance(item.func, ast.Name)
        and item.func.id == "verify_retained_electrical_evidence_closeout"
    ]
    assert len(calls) == 1
