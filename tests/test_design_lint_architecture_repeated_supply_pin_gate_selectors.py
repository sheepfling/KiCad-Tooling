"""Keep repeated supply-pin project-gate tests narrowly selectable."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "component.repeated_supply_pin_function"
TEST_PATH = "tests/test_verify_component_repeated_supply_pin_function.py"
TAG_TEST_PATH = "tests/test_lint_tag_selection_component_repeated_supply_pins.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
]


@pytest.mark.rule_gate_integrity
def test_rule_selector_collects_gate_fault_controls_policy_and_tag_selection() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(TEST_PATH, TAG_TEST_PATH))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{TEST_PATH}::test_project_gate_reviews_split_same_function_supply_pins[verify]",
        f"{TEST_PATH}::test_valid_or_more_specific_supply_pin_cases_are_quiet[shared-rail-verify]",
        f"{TEST_PATH}::test_project_policy_controls_repeated_supply_pin_review[exact-ignore-verify]",
        f"{TAG_TEST_PATH}::test_lint_tag_selects_repeated_supply_pin_rule_and_native_fixture",
    ):
        assert expected_node in result.stdout
