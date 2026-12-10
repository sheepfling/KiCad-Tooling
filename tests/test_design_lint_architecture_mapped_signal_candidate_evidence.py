"""Guard typed evidence ownership for source-mapped connector signal findings."""

from __future__ import annotations

import ast
import json
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_mapped_signal_sharing import (
    mapped_distinct_signal_contacts_sharing_net,
)
from kicad_tooling.hwrepo.connector_mapped_signal_split_nets import (
    mapped_repeated_signal_contacts_split_nets,
)
from kicad_tooling.hwrepo.design_lint_connector_mapped_signal_candidate_evidence import (
    MappedConnectorSignalCandidate,
    project_mapped_connector_signal_evidence,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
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

_EVIDENCE_OWNER = "design_lint_connector_mapped_signal_candidate_evidence.py"
_PROJECTOR = f"kicad_tooling/hwrepo/{_EVIDENCE_OWNER}#project_mapped_connector_signal_evidence"


@pytest.mark.parametrize(
    ("rule_id", "observed", "signal_names"),
    (
        (
            "connector.mapped_signals_share_net",
            signal_sharing_netlist(),
            ("CONTROL_A", "CONTROL_B"),
        ),
        (
            "connector.mapped_signals_split_nets",
            signal_sharing_netlist(first_net="CONTACT_A", second_net="CONTACT_B"),
            ("CONTROL_A", "control_a"),
        ),
    ),
)
def test_mapped_signal_candidate_retains_source_records_and_typed_projection(
    rule_id: str,
    observed: NetlistContract,
    signal_names: tuple[str, str],
) -> None:
    coverage = signal_sharing_coverage(observed, signal_names=signal_names)
    candidates = (
        mapped_distinct_signal_contacts_sharing_net(observed, coverage)
        if rule_id == "connector.mapped_signals_share_net"
        else mapped_repeated_signal_contacts_split_nets(observed, coverage)
    )

    (candidate,) = candidates
    assert isinstance(candidate, MappedConnectorSignalCandidate)
    assert candidate.source_evidence.observed is observed
    assert candidate.source_evidence.coverage == coverage
    assert candidate.source_evidence.rule_id == rule_id
    assert (
        candidate.evidence
        == project_mapped_connector_signal_evidence(candidate.source_evidence).evidence
    )


def test_mapped_signal_source_rejects_stale_contacts_and_tampered_projection() -> None:
    observed = signal_sharing_netlist()
    coverage = signal_sharing_coverage(observed)
    (candidate,) = mapped_distinct_signal_contacts_sharing_net(observed, coverage)
    assert isinstance(candidate, MappedConnectorSignalCandidate)
    source = candidate.source_evidence
    stale_contact = source.contacts[0].model_copy(update={"nets": ("OTHER_NET",)})

    with pytest.raises(ValueError, match="match current source-matched coverage"):
        replace(source, contacts=(stale_contact, *source.contacts[1:]))
    with pytest.raises(ValueError, match="typed source projection"):
        replace(candidate, evidence={"component_reference": ("J9",)})


def test_mapped_signal_adapters_only_build_typed_candidates() -> None:
    expected = {
        "connector_mapped_signal_sharing.py": "mapped_distinct_signal_contacts_sharing_net",
        "connector_mapped_signal_split_nets.py": "mapped_repeated_signal_contacts_split_nets",
    }
    for filename, function_name in expected.items():
        path = HWREPO / filename
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=filename)
        functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        function = functions[function_name]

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


def test_mapped_signal_catalog_keeps_predicate_owners_and_names_evidence_owner() -> None:
    catalog = json.loads((HWREPO / "design-lint-rules.json").read_text(encoding="utf-8"))
    rules = {item["rule_id"]: item for item in catalog["rules"]}
    expected_owners = {
        "connector.mapped_signals_share_net": (
            "kicad_tooling/hwrepo/connector_mapped_signal_sharing.py#"
            "mapped_distinct_signal_contacts_sharing_net"
        ),
        "connector.mapped_signals_split_nets": (
            "kicad_tooling/hwrepo/connector_mapped_signal_split_nets.py#"
            "mapped_repeated_signal_contacts_split_nets"
        ),
    }

    for rule_id, predicate_owner in expected_owners.items():
        rule = rules[rule_id]
        assert rule["implementation_owner"] == predicate_owner
        assert predicate_owner in rule["implementation_refs"]
        assert _PROJECTOR in rule["implementation_refs"]


def test_mapped_signal_evidence_owner_is_focused_and_source_aware() -> None:
    owner = HWREPO / _EVIDENCE_OWNER
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert {
        "MappedConnectorSignalFindingEvidence",
        "MappedConnectorSignalCandidate",
    } <= classes
    assert "project_mapped_connector_signal_evidence" in functions
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "connector_coverage"
        and any(alias.name == "source_matched_connector_pin_evidence" for alias in node.names)
        for node in tree.body
    )
