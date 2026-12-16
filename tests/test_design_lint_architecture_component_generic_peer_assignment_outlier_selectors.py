"""Keep peer-assignment outlier project-gate cases focused-selectable."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "component.generic_peer_pin_assignment_outlier"
TEST_PATH = "tests/test_verify_component_generic_peer_pin_assignment_outlier.py"
TAG_TEST_PATH = "tests/test_lint_tag_selection_component_generic_peer_assignment_outlier.py"

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.architecture]


@pytest.mark.rule_gate_integrity
def test_rule_selector_collects_assignment_outlier_gate_fault_controls_and_tag_selection() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(TEST_PATH, TAG_TEST_PATH))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{TEST_PATH}::test_project_review_exposes_generic_component_peer_assignment_outlier[verify]",
        f"{TEST_PATH}::test_generic_component_assignment_outlier_controls_are_quiet_at_project_gates[tie-at-half-verify]",
        f"{TEST_PATH}::test_project_policy_controls_generic_component_assignment_outlier[exact-ignore-verify]",
        f"{TAG_TEST_PATH}::test_lint_tag_selects_generic_peer_assignment_outlier_and_native_fixture",
    ):
        assert expected_node in result.stdout
