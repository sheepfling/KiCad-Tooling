"""Protect focused collection for generic connector power-input gate coverage."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.unconnected_power_input"
GATE_PATH = "tests/test_verify_connector_unconnected_power_input.py"
DIRECT_PATH = "tests/test_design_lint_power_pin_patterns.py"
PARITY_PATH = "tests/test_design_lint_mcp_parity_connector_coverage.py"
NATIVE_PATH = "tests/test_connector_generic_power_input_all_open_native.py"
TAG_PATH = "tests/test_lint_tag_selection_connector_unconnected_power_input.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_rule_selector_collects_gate_faults_controls_native_and_tag_cases() -> None:
    result = collect_rule_nodes(
        RULE_ID,
        test_paths=(GATE_PATH, DIRECT_PATH, PARITY_PATH, NATIVE_PATH, TAG_PATH),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{GATE_PATH}::test_generic_unconnected_power_input_fault_reaches_project_gates[verify]",
        f"{GATE_PATH}::test_assigned_generic_power_inputs_are_quiet_gate_controls[check_all]",
        f"{GATE_PATH}::test_project_policy_controls_open_power_inputs_at_both_gates[exact-ignore-check_all]",
        f"{DIRECT_PATH}::TestDesignLintPowerPinPatterns::test_generic_power_input_report_includes_native_evidence",
        f"{DIRECT_PATH}::TestDesignLintPowerPinPatterns::test_generic_connector_power_input_valid_controls_are_suppressed",
        f"{PARITY_PATH}::test_design_lint_connector_coverage_and_review_lifecycle",
        f"{NATIVE_PATH}::test_native_generic_power_input_fault_and_control_repeat[controller-10.0.0]",
        f"{NATIVE_PATH}::test_native_generic_power_input_fault_and_control_repeat[raspberry-pi-status-led-10.0.5]",
        f"{TAG_PATH}::test_lint_tag_selects_generic_connector_power_input_native_fixture",
    ):
        assert expected_node in result.stdout
