"""Guard source ownership for open peer power-input findings."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from kicad_tooling.hwrepo.design_lint_component_power_input_open_candidate_evidence import (
    ComponentPowerInputOpenAssignmentEvidence,
    ComponentPowerInputOpenAssignmentScan,
    ComponentPowerInputOpenCandidate,
    capture_component_power_input_open_scan,
    project_component_power_input_open_evidence,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

RULE_ID = "component.peer_power_input_open_assignment"
EVIDENCE_MODULE = "design_lint_component_power_input_open_candidate_evidence.py"


def test_open_peer_power_input_source_uses_a_focused_theme_owner() -> None:
    path = HWREPO / EVIDENCE_MODULE
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=EVIDENCE_MODULE)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert classes == {
        "ComponentPowerInputOpenAssignmentScan",
        "ComponentPowerInputOpenAssignmentEvidence",
        "ComponentPowerInputOpenCandidate",
    }
    assert {
        "capture_component_power_input_open_scan",
        "project_component_power_input_open_evidence",
    } <= functions
    assert ComponentPowerInputOpenAssignmentScan.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )
    assert ComponentPowerInputOpenAssignmentEvidence.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )
    assert ComponentPowerInputOpenCandidate.__module__.endswith(EVIDENCE_MODULE.removesuffix(".py"))
    assert capture_component_power_input_open_scan.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )
    assert project_component_power_input_open_evidence.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )


def test_open_peer_power_input_rule_catalog_names_source_evidence_regression() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    expected_refs = {
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#ComponentPowerInputOpenAssignmentScan",
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#ComponentPowerInputOpenAssignmentEvidence",
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#ComponentPowerInputOpenCandidate",
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#capture_component_power_input_open_scan",
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#project_component_power_input_open_evidence",
    }

    assert rule.default_mode == "review"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/component_power_input_peer_scan.py#"
        "scan_component_peer_power_input_open_assignments"
    )
    assert expected_refs <= set(rule.implementation_refs)
    assert (
        "tests.test_component_peer_power_input_source_evidence."
        "test_open_assignment_candidate_retains_exact_scan_and_rejects_source_drift"
    ) in rule.metamorphic_fixtures
    assert (
        "tests.test_component_peer_power_input_source_evidence."
        "test_common_named_peer_power_input_control_has_no_open_candidate"
    ) in rule.valid_control_fixtures


def test_component_peer_services_use_the_focused_source_owner() -> None:
    candidate_path = HWREPO / "design_lint_component_peer_candidates.py"
    candidate = ast.parse(candidate_path.read_text(encoding="utf-8"))
    evidence_import = "design_lint_component_power_input_open_candidate_evidence"

    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == evidence_import
        and {
            "ComponentPowerInputOpenCandidate",
            "capture_component_power_input_open_scan",
        }
        <= {alias.name for alias in node.names}
        for node in candidate.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "capture_component_power_input_open_scan"
        for node in ast.walk(candidate)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "from_scan"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "ComponentPowerInputOpenCandidate"
        for node in ast.walk(candidate)
    )
    assert not any(
        "ComponentPowerInputOpen" in line
        for line in (HWREPO / "models.py").read_text(encoding="utf-8").splitlines()
    )
