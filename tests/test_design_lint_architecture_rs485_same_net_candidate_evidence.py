"""Guard source-bound projections for the two RS-485 same-net rules."""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_rs485_same_net_candidate_evidence import (
    Rs485AbSameNetCandidate,
    Rs485AbSameNetFindingEvidence,
    Rs485DataSameNetCandidate,
    Rs485DataSameNetFindingEvidence,
)
from kicad_tooling.hwrepo.rs485_ab_same_net import rs485_ab_same_net_candidates
from kicad_tooling.hwrepo.rs485_same_net import rs485_data_input_output_same_net_candidates
from tests.design_lint_fixtures.rs485_ab_same_net import rs485_ab_same_net_netlist
from tests.design_lint_fixtures.rs485_data_same_net import rs485_data_same_net_netlist
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

OWNER = "kicad_tooling/hwrepo/design_lint_rs485_same_net_candidate_evidence.py"
RULES = {
    "bus.rs485_ab_same_net": (
        "rs485_ab_same_net.py",
        "rs485_ab_same_net_candidates",
        "Rs485AbSameNetCandidate",
        "project_rs485_ab_same_net_evidence",
    ),
    "bus.rs485_data_input_output_same_net": (
        "rs485_same_net.py",
        "rs485_data_input_output_same_net_candidates",
        "Rs485DataSameNetCandidate",
        "project_rs485_data_same_net_evidence",
    ),
}


@pytest.mark.parametrize(("rule_id", "expected"), tuple(RULES.items()))
def test_catalog_and_predicate_route_through_bounded_source_owner(
    rule_id: str,
    expected: tuple[str, str, str, str],
) -> None:
    rule_file, predicate, candidate_type, projector = expected
    owner = HWREPO / Path(OWNER).name
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in owner_tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in owner_tree.body if isinstance(node, ast.FunctionDef)}
    rule = next(item for item in rule_catalog().rules if item.rule_id == rule_id)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert candidate_type in classes
    assert projector in functions
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == f"kicad_tooling/hwrepo/{rule_file}#{predicate}"
    assert f"{OWNER}#{candidate_type}" in rule.implementation_refs
    assert f"{OWNER}#{projector}" in rule.implementation_refs

    predicate_path = HWREPO / rule_file
    tree = ast.parse(predicate_path.read_text(encoding="utf-8"), filename=predicate_path.name)
    function = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == predicate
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


def test_rs485_same_net_candidates_keep_exact_netlist_and_reject_stale_projection() -> None:
    ab_netlist = rs485_ab_same_net_netlist()
    ab_candidate = rs485_ab_same_net_candidates(ab_netlist)[0]
    data_netlist = rs485_data_same_net_netlist()
    data_candidate = rs485_data_input_output_same_net_candidates(data_netlist)[0]

    assert isinstance(ab_candidate, Rs485AbSameNetCandidate)
    assert isinstance(ab_candidate.source_evidence, Rs485AbSameNetFindingEvidence)
    assert ab_candidate.source_evidence.observed is ab_netlist
    assert isinstance(data_candidate, Rs485DataSameNetCandidate)
    assert isinstance(data_candidate.source_evidence, Rs485DataSameNetFindingEvidence)
    assert data_candidate.source_evidence.observed is data_netlist

    with pytest.raises(ValueError, match="assignment"):
        replace(ab_candidate.source_evidence, net="STALE_NET")
    with pytest.raises(ValueError, match="source projection"):
        replace(data_candidate, evidence={"component": ("U2",)})
