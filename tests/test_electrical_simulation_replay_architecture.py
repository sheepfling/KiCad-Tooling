"""Guard retained simulator replay as a typed evidence-stage owner."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

OWNER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_simulation_replay.py"
VERIFIER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence.py"


def test_retained_simulation_replay_has_a_focused_owner_and_result() -> None:
    tree = ast.parse(OWNER.read_text(), filename=str(OWNER))
    definitions = {
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    result = next(node for node in tree.body if isinstance(node, ast.ClassDef))
    fields = {
        node.target.id
        for node in result.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    artifact_imports = {
        item.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("electrical_artifact_access")
        for item in node.names
    }

    assert line_count(OWNER) < IMPLEMENTATION_MAX_LINES
    assert definitions == {"RetainedSimulationReplay", "replay_retained_simulation_evidence"}
    assert fields == {"checks"}
    assert artifact_imports == {
        "read_electrical_artifact",
        "read_electrical_artifact_model",
    }
    evidence_imports = {
        item.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("electrical_simulation_evidence")
        for item in node.names
    }
    assert evidence_imports == {
        "require_simulation_case_invocation",
        "simulator_version_executable",
    }


def test_verifier_orders_simulation_replay_after_command_inventory_admission() -> None:
    tree = ast.parse(VERIFIER.read_text(), filename=str(VERIFIER))
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "verify_electrical"
    )
    replay_imports = {
        item.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("electrical_simulation_replay")
        for item in node.names
    }
    inventory_check = next(
        node
        for node in function.body
        if isinstance(node, ast.If)
        and any(
            isinstance(item, ast.Call) and isinstance(item.func, ast.Name) and item.func.id == "set"
            for item in ast.walk(node.test)
        )
    )
    replay_assignment = next(
        node
        for node in function.body
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "replay_retained_simulation_evidence"
    )
    closeout_call = next(
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "verify_retained_electrical_evidence_closeout"
    )

    assert replay_imports == {"replay_retained_simulation_evidence"}
    assert inventory_check.lineno < replay_assignment.lineno < closeout_call.lineno
