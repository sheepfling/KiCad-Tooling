"""Guard typed source ownership for CAN TX/RX label mismatch findings."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.can_tx_rx_label_mismatch import can_tx_rx_label_mismatch_candidates
from kicad_tooling.hwrepo.design_lint_can_tx_rx_candidate_evidence import (
    CanTxRxLabelMismatchCandidate,
    CanTxRxLabelMismatchEvidence,
    project_can_tx_rx_label_mismatch_evidence,
)
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.can_tx_rx_same_net import can_tx_rx_same_net_netlist
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "bus.can_tx_rx_label_mismatch"
OWNER_PATH = "kicad_tooling/hwrepo/design_lint_can_tx_rx_candidate_evidence.py"


def _mismatch_source() -> NetlistContract:
    source = can_tx_rx_same_net_netlist(shared=False)
    return source.model_copy(update={"nets": {"CAN1_RX": ("U1.1",), "CAN1_TX": ("U1.2",)}})


def test_label_mismatch_rule_references_the_bounded_can_evidence_owner() -> None:
    owner = HWREPO / "design_lint_can_tx_rx_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert "CanTxRxLabelMismatchEvidence" in classes
    assert "CanTxRxLabelMismatchCandidate" in classes
    assert "project_can_tx_rx_label_mismatch_evidence" in functions
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/can_tx_rx_label_mismatch.py#can_tx_rx_label_mismatch_candidates"
    )
    assert f"{OWNER_PATH}#CanTxRxLabelMismatchEvidence" in rule.implementation_refs
    assert f"{OWNER_PATH}#CanTxRxLabelMismatchCandidate" in rule.implementation_refs
    assert f"{OWNER_PATH}#project_can_tx_rx_label_mismatch_evidence" in rule.implementation_refs


def test_label_mismatch_predicate_uses_only_the_typed_candidate_projection() -> None:
    path = HWREPO / "can_tx_rx_label_mismatch.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "can_tx_rx_label_mismatch_candidates"
    )
    calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]

    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in calls
    )
    assert not any(
        isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in calls
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_retains_and_revalidates_the_exact_source_projection() -> None:
    observed = _mismatch_source()
    candidates = can_tx_rx_label_mismatch_candidates(observed)
    candidate = next(item for item in candidates if item.subject.startswith("U1.1:"))

    assert isinstance(candidate, CanTxRxLabelMismatchCandidate)
    assert candidate.source_evidence.observed is observed
    assert candidate.source_evidence == CanTxRxLabelMismatchEvidence(
        observed=observed,
        reference="U1",
        pin="U1.1",
        pin_function="CAN1_TX",
        pin_role="tx",
        pin_channel="can:index1",
        net="CAN1_RX",
        net_role="rx",
        net_channel="can:index1",
    )
    assert (
        candidate.evidence
        == project_can_tx_rx_label_mismatch_evidence(candidate.source_evidence).evidence
    )
    assert tuple(candidate.evidence) == (
        "pin",
        "pin_function",
        "pin_role",
        "pin_channel",
        "net",
        "net_role",
        "net_channel",
    )

    with pytest.raises(ValueError, match="native inventory"):
        replace(candidate.source_evidence, pin="U1.99")
    with pytest.raises(ValueError, match="one exact current net assignment"):
        replace(candidate.source_evidence, observed=observed.model_copy(update={"nets": {}}))
    with pytest.raises(ValueError, match="current native net label"):
        replace(candidate.source_evidence, net_role="tx")
    channel_changed = observed.model_copy(
        update={"nets": {"CAN2_RX": ("U1.1",), "CAN2_TX": ("U1.2",)}}
    )
    with pytest.raises(ValueError, match="same channel"):
        replace(
            candidate.source_evidence,
            observed=channel_changed,
            net="CAN2_RX",
            net_channel="can:index2",
        )
