"""Guard typed source ownership for RS-485 A/B same-net findings."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_rs485_ab_same_net_candidate_evidence import (
    Rs485AbEndpoint,
    Rs485AbSameNetCandidate,
    project_rs485_ab_same_net_evidence,
)
from kicad_tooling.hwrepo.rs485_ab_same_net import rs485_ab_same_net_candidates
from tests.design_lint_fixtures.rs485_ab_same_net import rs485_ab_same_net_netlist
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "bus.rs485_ab_same_net"
OWNER_PATH = "kicad_tooling/hwrepo/design_lint_rs485_ab_same_net_candidate_evidence.py"


def test_rs485_ab_rule_references_a_bounded_typed_evidence_owner() -> None:
    owner = HWREPO / "design_lint_rs485_ab_same_net_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert classes >= {"Rs485AbEndpoint", "Rs485AbSameNetEvidence", "Rs485AbSameNetCandidate"}
    assert "project_rs485_ab_same_net_evidence" in functions
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/rs485_ab_same_net.py#rs485_ab_same_net_candidates"
    )
    assert f"{OWNER_PATH}#Rs485AbSameNetCandidate" in rule.implementation_refs


def test_rs485_ab_predicate_delegates_candidate_projection() -> None:
    path = HWREPO / "rs485_ab_same_net.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "rs485_ab_same_net_candidates"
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


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_retains_and_revalidates_its_exact_native_pair() -> None:
    observed = rs485_ab_same_net_netlist()
    (candidate,) = rs485_ab_same_net_candidates(observed)

    assert isinstance(candidate, Rs485AbSameNetCandidate)
    assert candidate.source_evidence.observed is observed
    assert candidate.source_evidence.a == Rs485AbEndpoint("U1.1", "A")
    assert candidate.source_evidence.b == Rs485AbEndpoint("U1.2", "B")
    assert (
        candidate.evidence == project_rs485_ab_same_net_evidence(candidate.source_evidence).evidence
    )

    with pytest.raises(ValueError, match="exact unique assignments"):
        replace(candidate.source_evidence, net="OTHER")
