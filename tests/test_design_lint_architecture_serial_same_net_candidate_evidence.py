"""Guard the serial TX/RX same-net source and digest route."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "bus.serial_tx_rx_same_net"
OWNER = "design_lint_serial_same_net_candidate_evidence.py"


def _function(module: str, name: str) -> ast.FunctionDef:
    path = HWREPO / module
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_serial_same_net_rule_uses_its_typed_source_owner() -> None:
    owner = HWREPO / OWNER
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert "SerialTxRxSameNetFindingEvidence" in classes
    assert "SerialSameNetCandidate" in classes
    assert "project_serial_same_net_evidence" in functions
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/serial_same_net.py#serial_tx_rx_same_net_candidates"
    )
    assert f"kicad_tooling/hwrepo/{OWNER}#SerialSameNetCandidate" in rule.implementation_refs
    assert (
        f"kicad_tooling/hwrepo/{OWNER}#project_serial_same_net_evidence" in rule.implementation_refs
    )

    predicate = _function("serial_same_net.py", "serial_tx_rx_same_net_candidates")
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


def test_netlist_digest_flows_through_prepared_serial_bus_inputs() -> None:
    serial_bus = _function("design_lint_serial_bus_candidates.py", "serial_protocol_bus_candidates")
    signal_call = next(
        node
        for node in ast.walk(serial_bus)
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

    signal_candidates = _function(
        "design_lint_serial_signal_candidates.py", "serial_signal_candidates"
    )
    evidence_call = next(
        node
        for node in ast.walk(signal_candidates)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "serial_tx_rx_same_net_candidates"
    )
    assert any(
        keyword.arg == "netlist_sha256"
        and isinstance(keyword.value, ast.Name)
        and keyword.value.id == "netlist_sha256"
        for keyword in evidence_call.keywords
    )
