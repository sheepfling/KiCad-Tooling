"""Guard typed source ownership for connector return-to-rail candidates."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_return_positive_rail_candidate_evidence import (
    ConnectorReturnPositiveRailCandidate,
    MappedConnectorReturnRole,
    NativeConnectorReturnRole,
    project_connector_return_positive_rail_evidence,
)
from kicad_tooling.hwrepo.connector_return_supply import return_pin_positive_rail_candidates
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.design_lint_fixtures.connector_coverage import (
    connector_return_role_catalog,
    connector_return_role_netlist,
    connector_return_role_reviews,
    inventory_review,
)
from tests.design_lint_fixtures.connector_return_supply import return_pin_positive_rail_netlist
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "connector.return_pin_on_positive_rail"
PREDICATE_OWNER = (
    "kicad_tooling/hwrepo/connector_return_supply.py#return_pin_positive_rail_candidates"
)
EVIDENCE_OWNER = "kicad_tooling/hwrepo/connector_return_positive_rail_candidate_evidence.py"


def _native_candidate() -> ConnectorReturnPositiveRailCandidate:
    (candidate,) = return_pin_positive_rail_candidates(
        return_pin_positive_rail_netlist(),
        netlist_sha256="a" * 64,
    )
    assert isinstance(candidate, ConnectorReturnPositiveRailCandidate)
    return candidate


def test_candidate_retains_native_source_and_exact_existing_projection() -> None:
    candidate = _native_candidate()

    assert candidate.source_evidence.observed is not None
    assert candidate.source_evidence.netlist_sha256 == "a" * 64
    assert candidate.source_evidence.role == NativeConnectorReturnRole("GND")
    assert candidate.subject == "J1.1: return assigned to +5V"
    assert candidate.evidence == {
        "J1.1": (
            "native_function=GND",
            "assigned_net=+5V",
            "positive_rail=recognized_by_net_name_or_attached_pin_function",
        )
    }
    assert (
        candidate.evidence
        == project_connector_return_positive_rail_evidence(candidate.source_evidence).evidence
    )


def test_candidate_retains_source_matched_mapped_return_role() -> None:
    observed = connector_return_role_netlist()
    nets = dict(observed.nets)
    del nets["SERIAL_RETURN"]
    nets["+5V"] = ("J2.3",)
    observed = observed.model_copy(
        update={"nets": nets, "pin_functions": {**observed.pin_functions, "J2.3": "Pin_3"}}
    )
    coverage = evaluate_connector_coverage(
        observed,
        ("usb-interface", "serial-interface"),
        connector_return_role_reviews(),
        interfaces=connector_return_role_catalog(),
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="b" * 64,
        inventory_review=inventory_review(),
    )

    candidate = next(
        item
        for item in return_pin_positive_rail_candidates(observed, connector_coverage=coverage)
        if item.subject.startswith("J2.3:")
    )

    assert isinstance(candidate, ConnectorReturnPositiveRailCandidate)
    assert isinstance(candidate.source_evidence.role, MappedConnectorReturnRole)
    assert candidate.source_evidence.connector_coverage is coverage
    assert candidate.evidence["J2.3"][0] == (
        "source_matched_interface_role=return;interface_pin=3;signal=RETURN"
    )


def test_stale_source_and_tampered_projection_are_rejected() -> None:
    candidate = _native_candidate()
    source = candidate.source_evidence

    with pytest.raises(ValueError, match="assignment must match"):
        replace(
            source,
            observed=source.observed.model_copy(update={"nets": {"GND": ("J1.1",)}}),
        )
    with pytest.raises(ValueError, match="role must match"):
        replace(source, role=NativeConnectorReturnRole("TX"))
    with pytest.raises(ValueError, match="retained source"):
        replace(candidate, evidence={"J1.1": ("assigned_net=GND",)})


def test_predicate_uses_typed_evidence_owner_and_catalog_registers_it() -> None:
    predicate_path = REPO_ROOT / "kicad_tooling/hwrepo/connector_return_supply.py"
    evidence_path = REPO_ROOT / EVIDENCE_OWNER
    predicate_tree = ast.parse(predicate_path.read_text(encoding="utf-8"))
    evidence_tree = ast.parse(evidence_path.read_text(encoding="utf-8"))
    predicate = next(
        node
        for node in predicate_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "return_pin_positive_rail_candidates"
    )
    calls = tuple(node for node in ast.walk(predicate) if isinstance(node, ast.Call))
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.implementation_owner == PREDICATE_OWNER
    assert PREDICATE_OWNER in rule.implementation_refs
    assert f"{EVIDENCE_OWNER}#ConnectorReturnPositiveRailSource" in rule.implementation_refs
    assert (
        f"{EVIDENCE_OWNER}#project_connector_return_positive_rail_evidence"
        in rule.implementation_refs
    )
    assert "kicad_tooling/hwrepo/netlist_pin_assignments.py#netlist_exact_pin_net_index" in (
        rule.implementation_refs
    )
    assert any(
        isinstance(call.func, ast.Attribute) and call.func.attr == "from_source_evidence"
        for call in calls
    )
    assert any(
        isinstance(call.func, ast.Name) and call.func.id == "netlist_exact_pin_net_index"
        for call in calls
    )
    assert not any(
        isinstance(call.func, ast.Name) and call.func.id == "Candidate" for call in calls
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "netlist_pin_assignments"
        and any(alias.name == "netlist_exact_pin_net_index" for alias in node.names)
        for node in predicate_tree.body
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "netlist_pin_assignments"
        and any(alias.name == "netlist_exact_pin_net_index" for alias in node.names)
        for node in evidence_tree.body
    )
    assert line_count(evidence_path) < IMPLEMENTATION_MAX_LINES
    assert {
        node.name
        for node in evidence_tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef))
    } >= {
        "ConnectorReturnPositiveRailSource",
        "ConnectorReturnPositiveRailCandidate",
        "connector_return_positive_rail_role",
        "project_connector_return_positive_rail_evidence",
    }
