"""Guard the retained electrical evidence admission owner and route."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

OWNER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence_admission.py"
COORDINATOR = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence.py"


def test_admission_is_owned_by_a_small_typed_stage() -> None:
    owner = ast.parse(OWNER.read_text(), filename=str(OWNER))
    definitions = {
        node.name
        for node in owner.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    assert line_count(OWNER) < IMPLEMENTATION_MAX_LINES
    assert {"ElectricalEvidenceAdmission", "admit_retained_electrical_evidence"} <= definitions


def test_verifier_consumes_admission_without_owning_its_inputs() -> None:
    coordinator = ast.parse(COORDINATOR.read_text(), filename=str(COORDINATOR))
    admission_imports = {
        item.name
        for node in coordinator.body
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("electrical_evidence_admission")
        for item in node.names
    }
    local_stage_calls = {
        node.func.id
        for node in ast.walk(coordinator)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert admission_imports == {"admit_retained_electrical_evidence"}
    assert "admit_retained_electrical_evidence" in local_stage_calls
    assert not any(
        isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("report_receipt_access")
        and any(item.name == "read_report_receipt" for item in node.names)
        for node in coordinator.body
    )
