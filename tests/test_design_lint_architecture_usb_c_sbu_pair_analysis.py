"""Guard shared USB-C SBU pair ownership and source routing."""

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

PAIR_OWNER = "kicad_tooling/hwrepo/usb_c_sbu_pair_analysis.py"
UNCONNECTED_EVIDENCE_OWNER = (
    "kicad_tooling/hwrepo/design_lint_usb_c_sbu_unconnected_pin_candidate_evidence.py"
)


def _function(path, name: str) -> ast.FunctionDef:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_sbu_pair_analysis_is_the_shared_source_owner() -> None:
    owner = HWREPO / "usb_c_sbu_pair_analysis.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert {"UsbCSbuRolePin", "UsbCSbuRolePair"} <= classes
    assert "usb_c_sbu_role_pairs" in functions

    for module in ("usb_c_sbu_same_net.py", "usb_c_sbu_unconnected_pin.py"):
        path = HWREPO / module
        parsed = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        imports_pair_scanner = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "usb_c_sbu_pair_analysis"
            and any(alias.name == "usb_c_sbu_role_pairs" for alias in node.names)
            for node in parsed.body
        )
        assert imports_pair_scanner
        assert not any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "Candidate"
            and any(keyword.arg == "evidence" for keyword in node.keywords)
            for node in ast.walk(parsed)
        )


def test_both_sbu_rules_reference_shared_pair_analysis() -> None:
    rules = {rule.rule_id: rule for rule in rule_catalog().rules}
    for rule_id in ("bus.usb_c_sbu_same_net", "bus.usb_c_sbu_unconnected_pin"):
        refs = rules[rule_id].implementation_refs
        assert f"{PAIR_OWNER}#usb_c_sbu_role_pairs" in refs
        assert f"{PAIR_OWNER}#UsbCSbuRolePair" in refs

    unconnected = rules["bus.usb_c_sbu_unconnected_pin"]
    assert UNCONNECTED_EVIDENCE_OWNER + "#UsbCSbuUnconnectedPinFindingEvidence" in (
        unconnected.implementation_refs
    )
    assert UNCONNECTED_EVIDENCE_OWNER + "#UsbCSbuUnconnectedPinCandidate" in (
        unconnected.implementation_refs
    )
    assert UNCONNECTED_EVIDENCE_OWNER + "#project_usb_c_sbu_unconnected_pin_evidence" in (
        unconnected.implementation_refs
    )

    for relative in (PAIR_OWNER, UNCONNECTED_EVIDENCE_OWNER):
        assert line_count(HWREPO / relative.rsplit("/", 1)[1]) < IMPLEMENTATION_MAX_LINES


def test_prepared_netlist_digest_reaches_the_unconnected_sbu_candidate() -> None:
    bus = _function(HWREPO / "design_lint_bus_candidates.py", "bus_candidates")
    unconnected_call = next(
        node
        for node in ast.walk(bus)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "unconnected_interface_candidates"
    )
    assert any(
        keyword.arg == "netlist_sha256"
        and isinstance(keyword.value, ast.Attribute)
        and isinstance(keyword.value.value, ast.Name)
        and keyword.value.value.id == "inputs"
        and keyword.value.attr == "netlist_sha256"
        for keyword in unconnected_call.keywords
    )

    interface = _function(
        HWREPO / "design_lint_unconnected_interface_candidates.py",
        "unconnected_interface_candidates",
    )
    sbu_call = next(
        node
        for node in ast.walk(interface)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "usb_c_sbu_unconnected_pin_candidates"
    )
    assert any(
        keyword.arg == "netlist_sha256"
        and isinstance(keyword.value, ast.Name)
        and keyword.value.id == "netlist_sha256"
        for keyword in sbu_call.keywords
    )

    for path in (
        HWREPO / "design_lint_bus_candidates.py",
        HWREPO / "design_lint_unconnected_interface_candidates.py",
        HWREPO / "usb_c_sbu_unconnected_pin.py",
    ):
        assert line_count(path) < IMPLEMENTATION_MAX_LINES
