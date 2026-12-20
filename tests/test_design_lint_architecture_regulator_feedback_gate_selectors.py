"""Keep regulator-feedback gate tests available to focused rule selectors."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "power.regulator_feedback_mismatch"
GATE_PATH = "tests/test_verify_regulator_feedback.py"
DIRECT_PATH = "tests/test_regulator_feedback.py"
TERMINAL_PATH = "tests/test_regulator_exact_terminals.py"
PARITY_PATH = "tests/test_design_lint_mcp_parity_regulator_feedback.py"
NATIVE_PATH = "tests/test_regulator_feedback_native_fixture.py"
TAG_PATH = "tests/test_lint_tag_selection_regulator_feedback.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_selector_collects_gate_faults_controls_parity_and_native_fixtures() -> None:
    result = collect_rule_nodes(
        RULE_ID,
        test_paths=(GATE_PATH, DIRECT_PATH, TERMINAL_PATH, PARITY_PATH, NATIVE_PATH, TAG_PATH),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{GATE_PATH}::test_feedback_value_fault_reaches_source_bound_project_gates[verify]",
        f"{GATE_PATH}::test_project_policy_controls_regulator_feedback_finding[exact-ignore-check_all]",
        f"{GATE_PATH}::test_valid_feedback_topologies_remain_quiet[exact-divider-verify]",
        f"{GATE_PATH}::test_unconfigured_feedback_map_does_not_infer_from_regulator_values[verify]",
        f"{DIRECT_PATH}::test_feedback_mismatch_is_order_stable_and_corrected_value_clears_it",
        f"{TERMINAL_PATH}::test_feedback_function_metadata_requires_exact_pin_number",
        f"{PARITY_PATH}::test_regulator_feedback_map_parity",
        f"{NATIVE_PATH}::test_native_regulator_feedback_faults_and_control_are_source_bound[10.0.0]",
        f"{TAG_PATH}::test_regulator_feedback_tag_requires_its_native_fixture",
    ):
        assert expected_node in result.stdout
