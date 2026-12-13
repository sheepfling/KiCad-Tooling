"""Guard focused collection for unanchored named power-output divergence."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.footprint_named_power_output_assignment_divergence_unanchored"
pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_rule_selector_collects_only_unanchored_named_power_output_regressions() -> None:
    result = collect_rule_nodes(RULE_ID)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = {line for line in result.stdout.splitlines() if line.startswith("tests/")}

    expected = {
        (
            "tests/test_connector_footprint_named_power_output_unanchored_divergence.py::"
            "test_unanchored_named_power_output_split_is_default_off_review_candidate"
        ),
        (
            "tests/test_connector_footprint_named_power_output_unanchored_divergence.py::"
            "test_common_or_ineligible_power_output_assignments_are_controls"
        ),
        (
            "tests/test_connector_footprint_named_power_output_unanchored_divergence.py::"
            "test_unanchored_named_power_output_candidate_obeys_policy_and_exact_ignore"
        ),
        (
            "tests/test_connector_footprint_named_power_output_unanchored_divergence.py::"
            "test_unanchored_named_power_output_finding_is_stable_under_mapping_order"
        ),
        (
            "tests/test_connector_footprint_named_power_output_unanchored_divergence_parity.py::"
            "test_unanchored_named_power_output_divergence_matches_cli_and_mcp"
        ),
    }
    allowed_modules = {
        "tests/test_connector_footprint_named_power_output_unanchored_divergence.py",
        "tests/test_connector_footprint_named_power_output_unanchored_divergence_parity.py",
        "tests/test_connector_footprint_named_power_output_unanchored_divergence_native_fixture_lane.py",
    }

    assert expected <= selected
    assert all(item.split("::", 1)[0] in allowed_modules for item in selected)
    assert any(
        "test_native_unanchored_named_power_output_fault_control_are_repeatable" in item
        for item in selected
    )
