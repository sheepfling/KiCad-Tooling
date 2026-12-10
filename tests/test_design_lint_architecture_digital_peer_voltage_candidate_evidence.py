"""Guard the shared typed projection for SPI and serial peer-voltage findings."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


def test_digital_peer_voltage_evidence_has_a_shared_small_owner() -> None:
    owner = HWREPO / "design_lint_digital_peer_voltage_candidate_evidence.py"
    model_owner = HWREPO / "digital_peer_voltage_models.py"
    adapters = (
        HWREPO / "design_lint_digital_peer_voltage_candidates.py",
        HWREPO / "design_lint_serial_peer_candidates.py",
    )
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    model_tree = ast.parse(model_owner.read_text(encoding="utf-8"), filename=model_owner.name)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(model_owner) < IMPLEMENTATION_MAX_LINES
    assert all(line_count(adapter) < IMPLEMENTATION_MAX_LINES for adapter in adapters)
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_digital_peer_voltage_evidence"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "DigitalPeerVoltageCandidate"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "DigitalPeerVoltageFindingEvidence"
        for node in model_tree.body
    )


@pytest.mark.parametrize(
    ("filename", "function_name"),
    [
        pytest.param(
            "design_lint_digital_peer_voltage_candidates.py",
            "digital_peer_voltage_candidates",
            id="shared-SPI-and-serial-adapter",
        ),
        pytest.param(
            "design_lint_serial_peer_candidates.py",
            "serial_voltage_candidates",
            id="serial-peer-adapter",
        ),
    ],
)
def test_peer_voltage_adapters_route_each_review_through_typed_evidence(
    filename: str,
    function_name: str,
) -> None:
    path = HWREPO / filename
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    adapter = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    called_names = {
        node.func.id
        for node in ast.walk(adapter)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert "digital_peer_voltage_finding_evidence" in called_names
    assert "digital_peer_voltage_candidates_from_sources" in called_names
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(adapter)
    )


def test_persisted_sources_reuse_the_same_candidate_constructor() -> None:
    path = HWREPO / "design_lint_digital_peer_voltage_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    adapter = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "digital_peer_voltage_candidates_from_sources"
    )

    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "digital_peer_voltage_candidate_from_source"
        for node in ast.walk(adapter)
    )
