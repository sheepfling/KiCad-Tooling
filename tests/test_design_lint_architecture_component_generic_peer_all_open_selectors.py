"""Keep component generic all-open project-gate cases selectable."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "component.generic_peer_pin_all_open"
TEST_PATH = "tests/test_verify_component_generic_peer_pin_all_open.py"
TAG_TEST_PATH = "tests/test_lint_tag_selection_component_generic_peer_all_open.py"

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.architecture]


@pytest.mark.rule_gate_integrity
def test_rule_selector_collects_component_peer_gate_fault_controls_and_policy() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(TEST_PATH, TAG_TEST_PATH))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{TEST_PATH}::test_project_review_exposes_generic_all_open_component_peer[verify]",
        f"{TEST_PATH}::test_assigned_component_peer_pins_are_valid_project_gate_controls[common-assignment-verify]",
        f"{TEST_PATH}::test_project_policy_controls_generic_component_peer_review[exact-ignore-verify]",
        f"{TAG_TEST_PATH}::test_lint_tag_selects_component_peer_rule_and_native_fixture",
    ):
        assert expected_node in result.stdout
