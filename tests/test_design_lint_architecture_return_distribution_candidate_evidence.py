"""Guard evidence ownership for authored connector return distribution."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_return_distribution_candidate_evidence import (
    ConnectorReturnDistributionEvidenceFields,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]


def test_return_distribution_projection_has_a_focused_owner() -> None:
    owner = HWREPO / "design_lint_return_distribution_candidate_evidence.py"
    adapter = HWREPO / "design_lint_return_distribution_candidates.py"
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(adapter) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_return_distribution_evidence"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "ConnectorReturnDistributionCandidate"
        for node in owner_tree.body
    )
    assert tuple(ConnectorReturnDistributionEvidenceFields.__annotations__) == (
        "profile",
        "connector",
        "interface",
        "signal_contact_count",
        "signal_pins",
        "return_contact_count",
        "return_pins",
        "supply_pins_excluded",
        "shield_pins_excluded",
        "other_pins_excluded",
        "unclassified_pins",
        "required_return_contact_count",
        "signal_to_return_ratio",
        "minimum_signal_pin_count",
        "maximum_signal_to_return_ratio",
        "basis",
        "issues",
    )


def test_candidate_adapter_routes_each_open_entry_without_inline_evidence() -> None:
    path = HWREPO / "design_lint_return_distribution_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    adapter = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "return_distribution_candidates"
    )
    loops = [node for node in ast.walk(adapter) if isinstance(node, ast.For)]

    assert len(loops) == 1
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "from_source_evidence"
        for node in ast.walk(loops[0])
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(adapter)
    )


def test_report_validator_reuses_the_full_live_candidate_projection() -> None:
    path = HWREPO / "design_lint_report_return_distribution_validation.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imported_names = {
        alias.name for node in tree.body if isinstance(node, ast.ImportFrom) for alias in node.names
    }
    calls = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert "return_distribution_candidates" in imported_names
    assert "validate_report_candidate_projection" in imported_names
    assert "project_return_distribution_evidence" not in imported_names
    assert "return_distribution_candidates" in calls
    assert "validate_report_candidate_projection" in calls
