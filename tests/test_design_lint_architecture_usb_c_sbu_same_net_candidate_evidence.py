"""Guard the USB-C SBU1/SBU2 same-net source and digest route."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint_bus_inputs import BusCandidateInputs
from kicad_tooling.hwrepo.design_lint_candidate_inputs import DesignLintCandidateInputs
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.models import NetlistContract
from tests.design_lint_candidate_inputs_support import candidate_inputs
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

OWNER = "kicad_tooling/hwrepo/design_lint_usb_c_sbu_same_net_candidate_evidence.py"
RULE_ID = "bus.usb_c_sbu_same_net"


def _function(path, name: str) -> ast.FunctionDef:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_rule_uses_a_focused_source_evidence_owner() -> None:
    owner = HWREPO / "design_lint_usb_c_sbu_same_net_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert "UsbCSbuSameNetFindingEvidence" in classes
    assert "UsbCSbuSameNetCandidate" in classes
    assert "project_usb_c_sbu_same_net_evidence" in functions
    assert rule.theme == "interfaces"
    assert (
        rule.implementation_owner
        == "kicad_tooling/hwrepo/usb_c_sbu_same_net.py#usb_c_sbu_same_net_candidates"
    )
    assert f"{OWNER}#UsbCSbuSameNetFindingEvidence" in rule.implementation_refs
    assert f"{OWNER}#UsbCSbuSameNetCandidate" in rule.implementation_refs
    assert f"{OWNER}#project_usb_c_sbu_same_net_evidence" in rule.implementation_refs

    predicate = _function(HWREPO / "usb_c_sbu_same_net.py", "usb_c_sbu_same_net_candidates")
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


def test_source_digest_flows_through_typed_bus_and_prepared_inputs() -> None:
    bus_function = _function(HWREPO / "design_lint_bus_candidates.py", "bus_candidates")
    sbu_call = next(
        node
        for node in ast.walk(bus_function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "usb_c_sbu_same_net_candidates"
    )
    assert any(
        keyword.arg == "netlist_sha256"
        and isinstance(keyword.value, ast.Attribute)
        and isinstance(keyword.value.value, ast.Name)
        and keyword.value.value.id == "inputs"
        and keyword.value.attr == "netlist_sha256"
        for keyword in sbu_call.keywords
    )

    preparation = _function(
        HWREPO / "design_lint_evaluation_preparation.py",
        "prepare_evaluation",
    )
    bus_input = next(
        node
        for node in ast.walk(preparation)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "BusCandidateInputs"
    )
    assert any(
        keyword.arg == "netlist_sha256"
        and isinstance(keyword.value, ast.Attribute)
        and isinstance(keyword.value.value, ast.Name)
        and keyword.value.value.id == "coach"
        and keyword.value.attr == "netlist_sha256"
        for keyword in bus_input.keywords
    )


def test_candidate_inputs_require_one_shared_netlist_digest() -> None:
    inputs = candidate_inputs(NetlistContract(components={}, nets={}))
    digest = "a" * 64

    with pytest.raises(ValueError, match="one netlist source digest"):
        replace(inputs, netlist_sha256=digest)

    updated = replace(
        inputs,
        bus=replace(inputs.bus, netlist_sha256=digest),
        netlist_sha256=digest,
    )
    assert isinstance(updated, DesignLintCandidateInputs)
    assert isinstance(updated.bus, BusCandidateInputs)
    assert updated.bus.netlist_sha256 == digest
