"""Keep the component-return gate fault, controls, and tag selector focused."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "component.repeated_return_pin_function"
TEST_PATH = "tests/test_verify_component_return_pin_domains.py"
TAG_TEST_PATH = "tests/test_lint_tag_selection_component_repeated_return_pins.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.return_path_lint,
    pytest.mark.architecture,
]


@pytest.mark.rule_gate_integrity
def test_rule_selector_collects_component_return_gate_fault_controls_and_tag_selection() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(TEST_PATH, TAG_TEST_PATH))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{TEST_PATH}::test_project_gate_reviews_split_component_return_pins[verify]",
        f"{TEST_PATH}::test_open_return_does_not_hide_other_split_at_project_gate[verify]",
        f"{TEST_PATH}::test_common_and_dnp_returns_are_quiet_gate_controls[common-return-verify]",
        f"{TEST_PATH}::test_project_policy_controls_split_component_return_review[project-block-verify]",
        f"{TAG_TEST_PATH}::test_lint_tag_selects_component_return_rule_and_native_fixture",
    ):
        assert expected_node in result.stdout
