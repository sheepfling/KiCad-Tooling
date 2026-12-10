"""Guard the RS-485 open-pin evidence-to-report boundary."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.interface_lint,
]


@pytest.mark.parametrize(
    ("module", "predicate", "evidence_model", "candidate_model"),
    (
        (
            "rs485_unconnected_data_pins.py",
            "rs485_unconnected_data_pin_candidates",
            "Rs485UnconnectedDataPinEvidence",
            "Rs485UnconnectedDataPinCandidate",
        ),
        (
            "rs485_unconnected_line_pin.py",
            "rs485_unconnected_line_pin_candidates",
            "Rs485UnconnectedLinePinEvidence",
            "Rs485UnconnectedLinePinCandidate",
        ),
    ),
)
def test_open_pair_predicate_projects_typed_source_evidence(
    module: str,
    predicate: str,
    evidence_model: str,
    candidate_model: str,
) -> None:
    path = HWREPO / module
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == predicate
    )
    nodes = tuple(ast.walk(function))

    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "rs485_transceiver_pin_inventories"
        for node in nodes
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == evidence_model
        and node.func.attr == "from_pair"
        for node in nodes
    )

    evidence_calls = [
        node
        for node in nodes
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == evidence_model
        and node.func.attr == "from_pair"
    ]
    assert len(evidence_calls) == 1
    evidence_factory = evidence_calls[0].func
    assert isinstance(evidence_factory, ast.Attribute)
    assert isinstance(evidence_factory.value, ast.Name)
    assert evidence_factory.value.id == evidence_model

    candidate_calls = [
        node
        for node in nodes
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.attr == "from_source_evidence"
    ]
    assert len(candidate_calls) == 1
    candidate_factory = candidate_calls[0].func
    assert isinstance(candidate_factory, ast.Attribute)
    assert isinstance(candidate_factory.value, ast.Name)
    assert candidate_factory.value.id == candidate_model
    assert len(candidate_calls[0].args) == 1
    source_argument = candidate_calls[0].args[0]
    assert isinstance(source_argument, ast.Name)
    assert source_argument.id == "evidence"

    assert not any(
        isinstance(node, ast.Attribute)
        and node.attr in {"nets", "pin_functions"}
        and isinstance(node.value, ast.Name)
        and node.value.id == "observed"
        for node in nodes
    )
