"""Guard focused collection for unanchored named power-input divergence."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.footprint_named_power_input_assignment_divergence_unanchored"
pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_rule_selector_collects_only_unanchored_named_power_input_regressions() -> None:
    result = collect_rule_nodes(RULE_ID)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = {line for line in result.stdout.splitlines() if line.startswith("tests/")}

    expected = {
        (
            "tests/test_connector_footprint_named_power_input_unanchored_divergence.py::"
            "test_unanchored_power_input_split_without_voltage_classification_is_reviewed"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_divergence.py::"
            "test_voltage_specific_and_anchored_power_input_cases_remain_with_existing_rules"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_divergence.py::"
            "test_common_or_ineligible_unanchored_power_inputs_are_controls"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_divergence.py::"
            "test_unanchored_power_input_candidate_obeys_policy_and_exact_ignore"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_divergence.py::"
            "test_unanchored_power_input_finding_is_stable_under_mapping_order"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_divergence_parity.py::"
            "test_unanchored_named_power_input_divergence_matches_cli_and_mcp"
        ),
    }
    allowed_modules = {
        "tests/test_connector_footprint_named_power_input_unanchored_divergence.py",
        "tests/test_connector_footprint_named_power_input_unanchored_divergence_parity.py",
        "tests/test_connector_footprint_named_power_input_unanchored_divergence_native_fixture_lane.py",
    }

    assert expected <= selected
    assert all(item.split("::", 1)[0] in allowed_modules for item in selected)
    assert any(
        "test_native_unanchored_named_power_input_fault_control_are_repeatable" in item
        for item in selected
    )
