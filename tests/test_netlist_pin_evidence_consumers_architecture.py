"""Keep analog coverage checks on the source-specific pin evidence owner."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
]


def _module(name: str) -> ast.Module:
    path = HWREPO / name
    return ast.parse(path.read_text(encoding="utf-8"), filename=path.name)


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def _imports_evidence_index(tree: ast.Module, *, include_record: bool = False) -> bool:
    required = {"netlist_pin_evidence_index"}
    if include_record:
        required.add("NetlistPinEvidenceIndex")
    return any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and required <= {alias.name for alias in node.names}
        for node in tree.body
    )


def _calls(function: ast.FunctionDef, name: str) -> int:
    return sum(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name
        for node in ast.walk(function)
    )


def _reads_index_attribute(function: ast.FunctionDef, attribute: str) -> bool:
    return any(
        isinstance(node, ast.Attribute)
        and node.attr == attribute
        and isinstance(node.value, ast.Name)
        and node.value.id == "pin_evidence"
        for node in ast.walk(function)
    )


def _pin_evidence_set_rebuilt(function: ast.FunctionDef) -> bool:
    return any(
        isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "pin_evidence" for target in node.targets
        )
        and isinstance(node.value, ast.SetComp)
        for node in ast.walk(function)
    )


def test_led_current_checks_use_the_shared_source_specific_evidence_index() -> None:
    tree = _module("led_current_range.py")
    evaluator = _function(tree, "evaluate_led_current_requirement")

    assert _imports_evidence_index(tree)
    assert _calls(evaluator, "netlist_pin_evidence_index") == 1
    assert _reads_index_attribute(evaluator, "observed_pin_evidence_keys")
    assert _reads_index_attribute(evaluator, "net_assignments")
    assert not _pin_evidence_set_rebuilt(evaluator)


@pytest.mark.parametrize(
    ("module_name", "scan_name", "evaluator_name"),
    (
        ("signal_dividers.py", "scan_signal_divider_map", "evaluate_signal_divider_requirement"),
        ("regulator_feedback.py", "scan_regulator_feedback_map", "_entry"),
    ),
)
def test_divider_scans_share_the_typed_index_across_requirements(
    module_name: str, scan_name: str, evaluator_name: str
) -> None:
    tree = _module(module_name)
    scan = _function(tree, scan_name)
    evaluator = _function(tree, evaluator_name)
    evidence_parameter = next(
        argument for argument in evaluator.args.args if argument.arg == "pin_evidence"
    )

    assert _imports_evidence_index(tree, include_record=True)
    assert _calls(scan, "netlist_pin_evidence_index") == 1
    assert ast.unparse(evidence_parameter.annotation) == "NetlistPinEvidenceIndex"
    assert _reads_index_attribute(evaluator, "observed_pin_evidence_keys")
    assert _reads_index_attribute(evaluator, "net_assignments")
    assert not _pin_evidence_set_rebuilt(evaluator)
