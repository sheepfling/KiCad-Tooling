"""Guard focused collection for unanchored named-signal divergence."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.footprint_named_signal_assignment_divergence_unanchored"
pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_rule_selector_collects_only_its_named_signal_divergence_regressions() -> None:
    result = collect_rule_nodes(RULE_ID)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = {line for line in result.stdout.splitlines() if line.startswith("tests/")}

    expected = {
        (
            "tests/test_connector_footprint_named_signal_unanchored_divergence.py::"
            "test_unanchored_named_signal_splits_are_opt_in_review_candidates"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_divergence.py::"
            "test_anchored_common_or_ineligible_signal_assignments_are_controls"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_divergence.py::"
            "test_unanchored_named_signal_candidate_is_stable_under_mapping_order"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_divergence_parity.py::"
            "test_unanchored_named_signal_divergence_matches_cli_and_mcp"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_divergence_native_fixture_lane.py::"
            "test_native_unanchored_named_signal_fault_control_are_repeatable[controller-10.0.0]"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_divergence_native_fixture_lane.py::"
            "test_native_unanchored_named_signal_fault_control_are_repeatable[raspberry-pi-status-led-10.0.5]"
        ),
    }
    allowed_modules = {
        "tests/test_connector_footprint_named_signal_unanchored_divergence.py",
        "tests/test_connector_footprint_named_signal_unanchored_divergence_parity.py",
        "tests/test_connector_footprint_named_signal_unanchored_divergence_native_fixture_lane.py",
    }

    assert expected <= selected
    assert all(item.split("::", 1)[0] in allowed_modules for item in selected)
    assert any("test_explicit_native_signal_types_are_supported" in item for item in selected)
    assert any(
        "test_unanchored_named_signal_candidates_obey_policy_and_exact_ignore" in item
        for item in selected
    )
