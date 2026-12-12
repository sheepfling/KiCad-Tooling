"""Guard typed connector peer-pin candidate evidence ownership."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo import (
    connector_peer_candidate_evidence,
    design_lint_connector_pin_candidates,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]


def test_repeated_and_generic_peer_findings_have_one_connector_evidence_owner() -> None:
    owner_path = HWREPO / "connector_peer_candidate_evidence.py"
    service_path = HWREPO / "design_lint_connector_pin_candidates.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"), filename=owner_path.name)

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_types"
        and "CandidateEvidenceProjection" in {alias.name for alias in node.names}
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_repeated_connector_pin_evidence"
        for node in owner_tree.body
    )
    scan_owner = next(
        node
        for node in owner_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "RepeatedConnectorPinScanEvidence"
    )
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "validate_source"
        for node in scan_owner.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "similar_connector_pin_groups"
        for node in ast.walk(scan_owner)
    )
    finding_owner = next(
        node
        for node in owner_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "RepeatedConnectorPinFindingEvidence"
    )
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "validate_source"
        for node in finding_owner.body
    )
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "project_connector_peer_pin_assignment_evidence"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "ConnectorPeerPinAssignmentScanEvidence"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "ConnectorPeerPinAssignmentFindingEvidence"
        for node in owner_tree.body
    )
    assert (
        design_lint_connector_pin_candidates.RepeatedConnectorPinCandidate
        is connector_peer_candidate_evidence.RepeatedConnectorPinCandidate
    )
    assert (
        design_lint_connector_pin_candidates.ConnectorPeerPinAssignmentCandidate
        is connector_peer_candidate_evidence.ConnectorPeerPinAssignmentCandidate
    )

    service_tree = ast.parse(service_path.read_text(encoding="utf-8"), filename=service_path.name)
    builders = [
        node
        for node in service_tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name in {"connector_pin_candidates", "scan_connector_pin_candidates"}
    ]
    builder = next(
        node
        for node in builders
        if any(
            isinstance(child, ast.For)
            and isinstance(child.iter, ast.Name)
            and child.iter.id == "repeated_connector_pin_groups"
            for child in ast.walk(node)
        )
    )
    scan_constructors = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "RepeatedConnectorPinScanEvidence"
    ]
    assert len(scan_constructors) == 1
    finding_constructors = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "RepeatedConnectorPinFindingEvidence"
    ]
    assert finding_constructors
    assert all(
        any(
            keyword.arg == "scan"
            and isinstance(keyword.value, ast.Name)
            and keyword.value.id == "repeated_connector_pin_scan"
            for keyword in call.keywords
        )
        for call in finding_constructors
    )
    routed_loops = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.For)
        and (
            isinstance(node.iter, ast.Name)
            and node.iter.id == "repeated_connector_pin_groups"
            or isinstance(node.iter, ast.Call)
            and isinstance(node.iter.func, ast.Name)
            and node.iter.func.id
            in {
                "connector_peer_pin_assignment_outliers",
                "connector_peer_pin_assignment_divergences",
            }
            or isinstance(node.iter, ast.Attribute)
            and isinstance(node.iter.value, ast.Name)
            and node.iter.value.id == "peer_assignment_scan"
            and node.iter.attr in {"outlier_findings", "divergence_findings"}
        )
    ]

    assert len(routed_loops) == 3
    for loop in routed_loops:
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "from_source_evidence"
            for node in ast.walk(loop)
        )
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(loop)
        )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for node in ast.walk(builder)
    )
