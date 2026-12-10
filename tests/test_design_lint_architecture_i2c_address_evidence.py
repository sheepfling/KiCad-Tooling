"""Guard the I2C address candidate source-evidence owner."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import (
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    line_count,
)

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
]


def test_i2c_address_candidates_delegate_wire_evidence_to_the_theme_owner() -> None:
    evidence_owner = HWREPO / "design_lint_i2c_address_candidate_evidence.py"
    candidate_source = HWREPO / "design_lint_i2c_candidates.py"
    tree = ast.parse(candidate_source.read_text(encoding="utf-8"))
    imports = {node.module for node in tree.body if isinstance(node, ast.ImportFrom)}
    address_functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name in {"i2c_address_candidates", "i2c_responder_coverage_candidates"}
    }

    assert line_count(evidence_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(candidate_source) < IMPLEMENTATION_MAX_LINES
    assert "design_lint_i2c_address_candidate_evidence" in imports
    assert set(address_functions) == {
        "i2c_address_candidates",
        "i2c_responder_coverage_candidates",
    }
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for function in address_functions.values()
        for node in ast.walk(function)
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence"
        for function in address_functions.values()
        for node in ast.walk(function)
    )


def test_unmapped_i2c_candidates_project_only_persisted_inventory_rows() -> None:
    candidate_source = HWREPO / "design_lint_i2c_candidates.py"
    scan_source = HWREPO / "i2c_addressing.py"
    candidate_tree = ast.parse(candidate_source.read_text(encoding="utf-8"))
    scan_tree = ast.parse(scan_source.read_text(encoding="utf-8"))
    candidate_function = next(
        node
        for node in candidate_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "i2c_responder_coverage_candidates"
    )
    scan_function = next(
        node
        for node in scan_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "scan_unmapped_i2c_responder_coverage"
    )
    transient_rescans = [
        node
        for node in ast.walk(candidate_function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "unmapped_i2c_responders"
    ]

    assert line_count(scan_source) < IMPLEMENTATION_MAX_LINES
    assert not transient_rescans
    assert any(
        isinstance(node, ast.Attribute) and node.attr == "unmapped_responder_coverage"
        for node in ast.walk(candidate_function)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "unmapped_i2c_responders"
        for node in ast.walk(scan_function)
    )


def test_i2c_address_map_scan_uses_the_canonical_typed_pin_index() -> None:
    source_path = HWREPO / "i2c_addressing.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=source_path.name)
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        for alias in node.names
    }
    scan = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "scan_i2c_address_map"
    )
    index_calls = [
        node
        for node in ast.walk(scan)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "netlist_pin_net_index"
    ]
    native_net_reads = [
        node
        for node in ast.walk(scan)
        if isinstance(node, ast.Attribute)
        and node.attr in {"items", "values"}
        and isinstance(node.value, ast.Attribute)
        and node.value.attr == "nets"
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == "observed"
    ]
    address_entry = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_address_entry"
    )
    assignment_parameter = next(
        argument for argument in address_entry.args.args if argument.arg == "nets_by_pin"
    )

    assert line_count(source_path) < IMPLEMENTATION_MAX_LINES
    assert {"NetlistPinNetIndex", "netlist_pin_net_index"} <= imports
    assert len(index_calls) == 1
    assert not native_net_reads
    assert isinstance(assignment_parameter.annotation, ast.Name)
    assert assignment_parameter.annotation.id == "NetlistPinNetIndex"
