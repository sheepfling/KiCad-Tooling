"""Guard typed source ownership for serial TX/RX same-net findings."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_serial_same_net_candidate_evidence import (
    SerialTxRxEndpoint,
    SerialTxRxSameNetCandidate,
    project_serial_tx_rx_same_net_evidence,
)
from kicad_tooling.hwrepo.serial_same_net import serial_tx_rx_same_net_candidates
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count
from tests.serial_participant_support import same_net_serial_netlist

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "bus.serial_tx_rx_same_net"
OWNER_PATH = "kicad_tooling/hwrepo/design_lint_serial_same_net_candidate_evidence.py"


def test_serial_same_net_rule_references_a_bounded_typed_evidence_owner() -> None:
    owner = HWREPO / "design_lint_serial_same_net_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert classes >= {
        "SerialTxRxEndpoint",
        "SerialTxRxSameNetFindingEvidence",
        "SerialTxRxSameNetCandidate",
    }
    assert "project_serial_tx_rx_same_net_evidence" in functions
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/serial_same_net.py#serial_tx_rx_same_net_candidates"
    )
    assert f"{OWNER_PATH}#SerialTxRxSameNetCandidate" in rule.implementation_refs


def test_serial_same_net_predicate_uses_only_the_typed_projection() -> None:
    path = HWREPO / "serial_same_net.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "serial_tx_rx_same_net_candidates"
    )

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "from_source_evidence"
        for node in ast.walk(function)
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for node in ast.walk(function)
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
    )


def test_candidate_retains_and_validates_its_exact_netlist_pair() -> None:
    observed = same_net_serial_netlist()
    (candidate,) = serial_tx_rx_same_net_candidates(observed)

    assert isinstance(candidate, SerialTxRxSameNetCandidate)
    assert candidate.source_evidence.observed is observed
    assert candidate.source_evidence.tx == SerialTxRxEndpoint("U1.1", "USART1_TX")
    assert candidate.source_evidence.rx == SerialTxRxEndpoint("U1.2", "USART1_RX")
    assert (
        candidate.evidence
        == project_serial_tx_rx_same_net_evidence(candidate.source_evidence).evidence
    )

    with pytest.raises(ValueError, match="current native functions"):
        replace(
            candidate.source_evidence,
            tx=SerialTxRxEndpoint("U1.99", "USART1_TX"),
        )


def test_candidate_source_treats_case_variant_net_names_as_distinct() -> None:
    observed = same_net_serial_netlist()
    (candidate,) = serial_tx_rx_same_net_candidates(observed)
    assert isinstance(candidate, SerialTxRxSameNetCandidate)
    nets = dict(observed.nets)
    del nets["UART1_DATA"]
    nets["UART1_DATA"] = ("U1.1",)
    nets["uart1_data"] = ("U1.2",)
    split_nets = observed.model_copy(update={"nets": nets})

    with pytest.raises(ValueError, match="one current assigned pin per role"):
        replace(candidate.source_evidence, observed=split_nets)
