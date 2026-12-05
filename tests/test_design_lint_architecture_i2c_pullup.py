"""Guard I2C pull-up candidate ownership and its compatibility facade."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import (
    FACADE_MAX_LINES,
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    line_count,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]


def test_bus_heuristics_compatibility_facade_stays_small() -> None:
    assert line_count(HWREPO / "bus_heuristics.py") < FACADE_MAX_LINES


def test_i2c_candidate_scan_delegates_wire_projection_to_the_theme_owner() -> None:
    adapter = HWREPO / "i2c_pullup_compatibility.py"
    evidence_owner = HWREPO / "design_lint_i2c_pullup_candidate_evidence.py"
    candidate_source = HWREPO / "design_lint_i2c_pullup_candidates.py"
    candidate_tree = ast.parse(candidate_source.read_text(encoding="utf-8"))
    imports = {node.module for node in candidate_tree.body if isinstance(node, ast.ImportFrom)}

    assert line_count(adapter) < IMPLEMENTATION_MAX_LINES
    assert line_count(evidence_owner) < IMPLEMENTATION_MAX_LINES
    assert "i2c_pullup_heuristics" in imports
    assert "design_lint_i2c_pullup_candidate_evidence" in imports
    assert "i2c_pullup_compatibility" not in imports
    assert "bus_heuristics" not in imports
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence"
        for node in ast.walk(candidate_tree)
    )


def test_i2c_pullup_requirement_coverage_has_a_focused_source_owner() -> None:
    owner = HWREPO / "i2c_pullup_contract_coverage.py"
    array_owner = HWREPO / "i2c_pullup_array_coverage.py"
    connector_owner = HWREPO / "i2c_pullup_connector_coverage.py"
    native_owner = HWREPO.parent / "ci_hosted_i2c_pullup_coverage.py"
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.i2c_pullup_contract_coverage"
    )
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    imports = {node.module for node in owner_tree.body if isinstance(node, ast.ImportFrom)}
    native_tree = ast.parse(native_owner.read_text(encoding="utf-8"), filename=native_owner.name)
    native_functions = {node.name for node in native_tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(array_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(connector_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(native_owner) < IMPLEMENTATION_MAX_LINES
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/i2c_pullup_contract_coverage.py#"
        "i2c_pullup_contract_coverage_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/i2c_pullup_connector_coverage.py#"
        "i2c_pullup_connector_coverage_entries"
    ) in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/i2c_pullup_array_coverage.py#i2c_pullup_array_hints"
    ) in rule.implementation_refs
    assert (
        "kicad_tooling/ci_hosted_i2c_pullup_coverage.py#i2c_pullup_contract_coverage_fixture_lane"
    ) in rule.implementation_refs
    assert "i2c_pullup_contract_coverage_fixture_lane" in native_functions
    assert "i2c_pullup_array_coverage" in imports
    assert "i2c_pullup_models" in imports
    assert "i2c_addressing" in imports
    assert "resistor_paths" in imports


def test_i2c_pullup_heuristics_delegates_connector_coverage_to_its_owner() -> None:
    source = HWREPO / "i2c_pullup_heuristics.py"
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.name)
    imports = {node.module for node in tree.body if isinstance(node, ast.ImportFrom)}

    assert "i2c_pullup_connector_coverage" in imports
    assert "i2c_connector_signal_endpoints" not in imports
