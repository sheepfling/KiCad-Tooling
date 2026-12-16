"""Keep same-voltage supply-input project gates focused-selectable."""

from __future__ import annotations

import pytest

from tests.design_lint_fixtures.same_voltage_power_inputs import RULE_ID
from tests.design_lint_rule_selector_support import collect_rule_nodes

TEST_PATH = "tests/test_verify_component_same_voltage_power_inputs_split.py"
TAG_TEST_PATH = "tests/test_lint_tag_selection_component_same_voltage_power_inputs.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
]


@pytest.mark.rule_gate_integrity
def test_rule_selector_collects_same_voltage_power_gate_fault_controls_and_tag_selection() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(TEST_PATH, TAG_TEST_PATH))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{TEST_PATH}::test_project_review_exposes_split_same_voltage_ic_supply_inputs[verify]",
        f"{TEST_PATH}::test_same_voltage_ic_supply_controls_stay_quiet_at_project_gates[common-net-verify]",
        f"{TEST_PATH}::test_project_policy_controls_same_voltage_ic_supply_review[exact-ignore-verify]",
        f"{TAG_TEST_PATH}::test_lint_tag_selects_same_voltage_power_input_rule_and_native_fixture",
    ):
        assert expected_node in result.stdout
