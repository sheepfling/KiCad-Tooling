"""Guard source ownership for mapped connector signal-share findings."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_mapped_signal_sharing import (
    mapped_distinct_signal_contacts_sharing_net,
)
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_connector_mapped_signal_candidate_evidence import (
    MappedConnectorSignalCandidate,
    project_mapped_connector_signal_evidence,
)
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

OWNER_PATH = "kicad_tooling/hwrepo/design_lint_connector_mapped_signal_candidate_evidence.py"
RULE_ID = "connector.mapped_signals_share_net"
PREDICATE = (
    "kicad_tooling/hwrepo/connector_mapped_signal_sharing.py#"
    "mapped_distinct_signal_contacts_sharing_net"
)


def test_mapped_signal_share_rule_references_the_bounded_typed_owner() -> None:
    owner = HWREPO / "design_lint_connector_mapped_signal_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    required_refs = {
        f"{OWNER_PATH}#MappedConnectorSignalFindingEvidence",
        f"{OWNER_PATH}#MappedConnectorSignalCandidate",
        f"{OWNER_PATH}#project_mapped_connector_signal_evidence",
        f"{OWNER_PATH}#source_matched_generic_connector_signal_contacts",
    }

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert classes >= {"MappedConnectorSignalFindingEvidence", "MappedConnectorSignalCandidate"}
    assert functions >= {
        "source_matched_generic_connector_signal_contacts",
        "project_mapped_connector_signal_evidence",
    }

    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    assert rule.theme == "connectors"
    assert rule.implementation_owner == PREDICATE
    assert required_refs <= set(rule.implementation_refs)


def test_mapped_signal_share_predicate_delegates_candidate_projection() -> None:
    filename = "connector_mapped_signal_sharing.py"
    function_name = "mapped_distinct_signal_contacts_sharing_net"
    path = HWREPO / filename
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=filename)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == function_name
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
def test_share_candidate_retains_current_netlist_and_connector_coverage() -> None:
    observed = signal_sharing_netlist()
    coverage = signal_sharing_coverage(observed, signal_names=("CONTROL_A", "CONTROL_B"))
    (candidate,) = mapped_distinct_signal_contacts_sharing_net(observed, coverage)

    assert isinstance(candidate, MappedConnectorSignalCandidate)
    assert candidate.source_evidence.observed is observed
    assert candidate.source_evidence.coverage == coverage
    assert (
        candidate.evidence
        == project_mapped_connector_signal_evidence(candidate.source_evidence).evidence
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_typed_mapped_signal_record_rejects_stale_source_and_incomplete_coverage() -> None:
    observed = signal_sharing_netlist()
    coverage = signal_sharing_coverage(observed, signal_names=("CONTROL_A", "CONTROL_B"))
    (candidate,) = mapped_distinct_signal_contacts_sharing_net(observed, coverage)
    stale_source = observed.model_copy(
        update={"pin_functions": {**observed.pin_functions, "J1.1": "9"}}
    )

    with pytest.raises(ValueError, match="current fitted connector evidence"):
        replace(candidate.source_evidence, observed=stale_source)
    with pytest.raises(ValueError, match="complete catalog evidence"):
        replace(
            candidate.source_evidence, coverage=coverage.model_copy(update={"status": "INCOMPLETE"})
        )
