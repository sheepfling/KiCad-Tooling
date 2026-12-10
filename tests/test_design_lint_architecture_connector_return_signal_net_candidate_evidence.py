"""Guard typed source ownership for connector return/signal candidates."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_return_signal_net_candidate_evidence import (
    ConnectorReturnProtocolSignalCandidate,
    project_connector_return_protocol_signal_evidence,
)
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_return_domain_candidates import return_domain_candidates
from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "connector.return_pin_shares_protocol_signal_net"
PREDICATE_OWNER = (
    "kicad_tooling/hwrepo/connector_return_signal_net.py#return_pin_protocol_signal_net_candidates"
)
EVIDENCE_PATH = "kicad_tooling/hwrepo/connector_return_signal_net_candidate_evidence.py"


def _observed() -> NetlistContract:
    return NetlistContract(
        components={"J1": ComponentContract(value="Synthetic two-pin port", footprint="")},
        nets={"SDA_BUS": ("J1.1", "J1.2")},
        component_symbols={"J1": "Connector_Generic:Conn_01x02"},
        component_pin_numbers={"J1": ("1", "2")},
        pin_functions={"J1.1": "GND", "J1.2": "SDA"},
    )


def _candidate() -> ConnectorReturnProtocolSignalCandidate:
    candidate = next(
        item
        for item in return_domain_candidates(_observed(), netlist_sha256="a" * 64)
        if item.rule_id == RULE_ID
    )
    assert isinstance(candidate, ConnectorReturnProtocolSignalCandidate)
    return candidate


def test_candidate_retains_netlist_identity_and_existing_evidence_projection() -> None:
    observed = _observed()
    candidate = next(
        item
        for item in return_domain_candidates(observed, netlist_sha256="a" * 64)
        if item.rule_id == RULE_ID
    )

    assert isinstance(candidate, ConnectorReturnProtocolSignalCandidate)
    assert candidate.source_evidence.observed is observed
    assert candidate.source_evidence.netlist_sha256 == "a" * 64
    assert candidate.source_evidence.connector_coverage is None
    assert candidate.source_evidence.return_pins == ("J1.1",)
    assert candidate.source_evidence.signal_roles[0].pin == "J1.2"
    assert candidate.subject == (
        "connector return pins J1.1 and protocol signal pins J1.2 share native net SDA_BUS"
    )
    assert candidate.evidence == {
        "assigned_net": ("SDA_BUS",),
        "return_pins": ("J1.1",),
        "signal_pins": ("J1.2",),
        "signal_pin_roles": ("J1.2: native_function=SDA; protocol_role=I2C SDA",),
    }
    assert (
        candidate.evidence
        == project_connector_return_protocol_signal_evidence(candidate.source_evidence).evidence
    )


def test_stale_pin_assignment_and_tampered_role_or_projection_are_rejected() -> None:
    candidate = _candidate()
    source = candidate.source_evidence
    stale = source.observed.model_copy(update={"nets": {"GND": ("J1.1",), "SDA_BUS": ("J1.2",)}})

    with pytest.raises(ValueError, match="return assignment must match"):
        replace(source, observed=stale)
    wrong_role = replace(source.signal_roles[0], protocol_role="I2C SCL")
    with pytest.raises(ValueError, match="Protocol signal role must match"):
        replace(source, signal_roles=(wrong_role,))
    with pytest.raises(ValueError, match="retained source"):
        replace(candidate, evidence={"assigned_net": ("GND",)})


def test_case_variant_pin_alias_assigned_to_another_net_is_rejected() -> None:
    source = _candidate().source_evidence
    ambiguous_return = source.observed.model_copy(
        update={"nets": {**source.observed.nets, "AUX": ("j1.1",)}}
    )
    ambiguous_signal = source.observed.model_copy(
        update={"nets": {**source.observed.nets, "AUX": ("j1.2",)}}
    )

    with pytest.raises(ValueError, match="return assignment must match"):
        replace(source, observed=ambiguous_return)
    with pytest.raises(ValueError, match="Protocol signal assignment must match"):
        replace(source, observed=ambiguous_signal)


def test_catalog_and_predicate_keep_their_owners_and_register_evidence_route() -> None:
    predicate_path = REPO_ROOT / "kicad_tooling/hwrepo/connector_return_signal_net.py"
    evidence_path = REPO_ROOT / EVIDENCE_PATH
    predicate_tree = ast.parse(predicate_path.read_text(encoding="utf-8"))
    evidence_tree = ast.parse(evidence_path.read_text(encoding="utf-8"))
    predicate = next(
        node
        for node in predicate_tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "return_pin_protocol_signal_net_candidates"
    )
    calls = tuple(node for node in ast.walk(predicate) if isinstance(node, ast.Call))
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    evidence_refs = {
        f"{EVIDENCE_PATH}#{name}"
        for name in (
            "ConnectorReturnProtocolSignalSource",
            "ConnectorReturnProtocolSignalCandidate",
            "project_connector_return_protocol_signal_evidence",
        )
    }

    assert rule.implementation_owner == PREDICATE_OWNER
    assert PREDICATE_OWNER in rule.implementation_refs
    assert evidence_refs <= set(rule.implementation_refs)
    assert any(
        isinstance(call.func, ast.Attribute) and call.func.attr == "from_source_evidence"
        for call in calls
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and "netlist_pin_net_index" in {alias.name for alias in node.names}
        for node in predicate_tree.body
    )
    assert any(
        isinstance(call.func, ast.Name) and call.func.id == "netlist_pin_net_index"
        for call in calls
    )
    assert not any(
        isinstance(call.func, ast.Name) and call.func.id == "Candidate" for call in calls
    )
    assert line_count(evidence_path) < IMPLEMENTATION_MAX_LINES
    source_init = next(
        node
        for node in evidence_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ConnectorReturnProtocolSignalSource"
    )
    post_init = next(
        node
        for node in source_init.body
        if isinstance(node, ast.FunctionDef) and node.name == "__post_init__"
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and {alias.name for alias in node.names} >= {"NetlistPinNetIndex", "netlist_pin_net_index"}
        for node in evidence_tree.body
    )
    assert any(
        isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "nets_by_pin"
        and isinstance(node.annotation, ast.Name)
        and node.annotation.id == "NetlistPinNetIndex"
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "netlist_pin_net_index"
        for node in post_init.body
    )
    assert {
        node.name
        for node in evidence_tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef))
    } >= {
        "ConnectorProtocolSignalRoleEvidence",
        "ConnectorReturnProtocolSignalSource",
        "ConnectorReturnProtocolSignalCandidate",
        "connector_mapped_return_signal_nets",
        "protocol_signal_role",
        "project_connector_return_protocol_signal_evidence",
    }
