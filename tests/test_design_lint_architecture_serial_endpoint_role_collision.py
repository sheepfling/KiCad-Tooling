"""Keep serial endpoint role collision analysis in its theme-owned service."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]

ROOT = Path(__file__).resolve().parents[1]
OWNER = "kicad_tooling/hwrepo/serial_endpoint_role_collision.py"
OWNER_FUNCTION = "serial_endpoint_role_collision_candidates"
EVIDENCE_OWNER = "design_lint_serial_endpoint_role_candidate_evidence.py"
RULE_ID = "bus.serial_endpoint_role_collision"


def test_catalog_points_to_bounded_serial_role_owner_and_dispatches_it() -> None:
    catalog = json.loads((ROOT / "kicad_tooling/hwrepo/design-lint-rules.json").read_text())
    rule = next(item for item in catalog["rules"] if item["rule_id"] == RULE_ID)
    owner_path = ROOT / OWNER
    evidence_path = ROOT / "kicad_tooling/hwrepo" / EVIDENCE_OWNER
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
    evidence_tree = ast.parse(evidence_path.read_text(encoding="utf-8"))
    owner_names = {
        node.name
        for node in owner_tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    evidence_classes = {node.name for node in evidence_tree.body if isinstance(node, ast.ClassDef)}
    evidence_functions = {
        node.name for node in evidence_tree.body if isinstance(node, ast.FunctionDef)
    }
    dispatcher_path = ROOT / "kicad_tooling/hwrepo/design_lint_serial_signal_candidates.py"
    dispatcher = ast.parse(dispatcher_path.read_text(encoding="utf-8"))

    assert len(owner_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(evidence_path.read_text(encoding="utf-8").splitlines()) < 500
    assert rule["theme"] == "interfaces"
    assert rule["implementation_owner"] == f"{OWNER}#{OWNER_FUNCTION}"
    assert rule["implementation_owner"] in rule["implementation_refs"]
    assert OWNER_FUNCTION in owner_names
    assert "SerialEndpointRoleCollisionFindingEvidence" in evidence_classes
    assert "SerialEndpointRoleCollisionCandidate" in evidence_classes
    assert "project_serial_endpoint_role_collision_evidence" in evidence_functions
    assert (
        f"kicad_tooling/hwrepo/{EVIDENCE_OWNER}#SerialEndpointRoleCollisionFindingEvidence"
        in rule["implementation_refs"]
    )
    assert (
        f"kicad_tooling/hwrepo/{EVIDENCE_OWNER}#SerialEndpointRoleCollisionCandidate"
        in rule["implementation_refs"]
    )
    assert (
        f"kicad_tooling/hwrepo/{EVIDENCE_OWNER}#project_serial_endpoint_role_collision_evidence"
        in rule["implementation_refs"]
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "serial_endpoint_role_collision"
        and any(alias.name == OWNER_FUNCTION for alias in node.names)
        for node in dispatcher.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == OWNER_FUNCTION
        for node in ast.walk(dispatcher)
    )

    predicate = next(
        node
        for node in owner_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == OWNER_FUNCTION
    )
    calls = [node for node in ast.walk(predicate) if isinstance(node, ast.Call)]
    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in calls
    )
    assert not any(
        isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in calls
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(predicate)
    )


def test_prepared_serial_bus_digest_reaches_endpoint_evidence_owner() -> None:
    bus_path = ROOT / "kicad_tooling/hwrepo/design_lint_serial_bus_candidates.py"
    bus_tree = ast.parse(bus_path.read_text(encoding="utf-8"))
    bus_function = next(
        node
        for node in bus_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "serial_protocol_bus_candidates"
    )
    signal_call = next(
        node
        for node in ast.walk(bus_function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "serial_signal_candidates"
    )
    assert any(
        keyword.arg == "netlist_sha256"
        and isinstance(keyword.value, ast.Attribute)
        and isinstance(keyword.value.value, ast.Name)
        and keyword.value.value.id == "inputs"
        and keyword.value.attr == "netlist_sha256"
        for keyword in signal_call.keywords
    )

    signal_path = ROOT / "kicad_tooling/hwrepo/design_lint_serial_signal_candidates.py"
    signal_tree = ast.parse(signal_path.read_text(encoding="utf-8"))
    signal_function = next(
        node
        for node in signal_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "serial_signal_candidates"
    )
    evidence_call = next(
        node
        for node in ast.walk(signal_function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == OWNER_FUNCTION
    )
    assert any(
        keyword.arg == "netlist_sha256"
        and isinstance(keyword.value, ast.Name)
        and keyword.value.id == "netlist_sha256"
        for keyword in evidence_call.keywords
    )
