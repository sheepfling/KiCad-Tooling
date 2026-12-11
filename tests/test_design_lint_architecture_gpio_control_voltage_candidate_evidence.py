"""Guard the GPIO control-voltage evidence owner and its shared map matcher."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_gpio_control_voltage_candidate_evidence import (
    GpioControlInputVoltageCandidate,
    GpioControlInputVoltageEvidence,
    project_gpio_control_input_voltage_evidence,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

RULE_ID = "power.gpio_to_control_input_voltage_review"
EVIDENCE_MODULE = "design_lint_gpio_control_voltage_candidate_evidence.py"


def test_gpio_control_voltage_rule_retains_a_focused_power_evidence_owner() -> None:
    path = HWREPO / EVIDENCE_MODULE
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=EVIDENCE_MODULE)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    expected_refs = {
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#GpioControlInputVoltageEvidence",
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#GpioControlInputVoltageCandidate",
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#project_gpio_control_input_voltage_evidence",
        "kicad_tooling/hwrepo/digital_peer_voltage_analysis.py#fully_mapped_endpoint_pair",
    }

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert classes == {"GpioControlInputVoltageEvidence", "GpioControlInputVoltageCandidate"}
    assert "project_gpio_control_input_voltage_evidence" in functions
    assert rule.theme == "power"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/power_gpio_control_voltage.py#"
        "gpio_to_control_input_voltage_candidates"
    )
    assert expected_refs <= set(rule.implementation_refs)
    assert GpioControlInputVoltageEvidence.__module__.endswith(EVIDENCE_MODULE.removesuffix(".py"))
    assert GpioControlInputVoltageCandidate.__module__.endswith(EVIDENCE_MODULE.removesuffix(".py"))
    assert project_gpio_control_input_voltage_evidence.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )
    assert (
        "tests.test_gpio_control_input_voltage."
        "test_gpio_candidate_retains_and_revalidates_typed_source_evidence"
    ) in rule.metamorphic_fixtures


def test_gpio_predicate_uses_the_typed_candidate_and_shared_exact_map_matcher() -> None:
    predicate_path = HWREPO / "power_gpio_control_voltage.py"
    predicate_tree = ast.parse(predicate_path.read_text(encoding="utf-8"))
    predicate = next(
        node
        for node in predicate_tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "gpio_to_control_input_voltage_candidates"
    )
    calls = [node for node in ast.walk(predicate) if isinstance(node, ast.Call)]
    helper_path = HWREPO / "digital_peer_voltage_analysis.py"
    helper_tree = ast.parse(helper_path.read_text(encoding="utf-8"))
    mapped_link = next(
        node
        for node in helper_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "fully_mapped_link"
    )

    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in calls
    )
    assert any(
        isinstance(node.func, ast.Name) and node.func.id == "fully_mapped_endpoint_pair"
        for node in calls
    )
    assert not any(
        isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in calls
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(predicate)
    )
    assert any(
        isinstance(node.func, ast.Name) and node.func.id == "fully_mapped_endpoint_pair"
        for node in ast.walk(mapped_link)
        if isinstance(node, ast.Call)
    )
