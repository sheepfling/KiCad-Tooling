"""Guard focused collection for unanchored named power-input open review."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.footprint_named_power_input_open_outlier_unanchored"
pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_rule_selector_collects_only_its_power_input_open_regressions() -> None:
    result = collect_rule_nodes(RULE_ID)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = {line for line in result.stdout.splitlines() if line.startswith("tests/")}

    expected = {
        (
            "tests/test_connector_footprint_named_power_input_unanchored_open.py::"
            "test_unanchored_named_power_input_open_is_reviewed_by_default"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_open.py::"
            "test_anchored_or_ineligible_power_input_opens_are_controls"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_open.py::"
            "test_unanchored_named_power_input_open_obeys_mode_and_exact_ignore"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_open.py::"
            "test_unanchored_named_power_input_open_is_stable_under_mapping_order"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_open_parity.py::"
            "test_unanchored_named_power_input_open_matches_cli_and_mcp"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_open_native_fixture_lane.py::"
            "test_native_unanchored_named_power_input_open_fault_control_repeatably[controller-10.0.0]"
        ),
        (
            "tests/test_connector_footprint_named_power_input_unanchored_open_native_fixture_lane.py::"
            "test_native_unanchored_named_power_input_open_fault_control_repeatably[raspberry-pi-status-led-10.0.5]"
        ),
    }
    allowed_modules = {
        "tests/test_connector_footprint_named_power_input_unanchored_open.py",
        "tests/test_connector_footprint_named_power_input_unanchored_open_parity.py",
        "tests/test_connector_footprint_named_power_input_unanchored_open_native_fixture_lane.py",
        "tests/test_verify_connector_named_power_input_open.py",
    }

    assert expected <= selected
    assert all(item.split("::", 1)[0] in allowed_modules for item in selected)
    assert any(
        "test_unanchored_named_power_input_fixture_sources_match_reviewed_hashes" in item
        for item in selected
    )
    assert any(
        "test_unanchored_named_power_input_sources_are_registered_for_native_capture" in item
        for item in selected
    )
    assert any(
        "test_unanchored_named_power_input_open_is_visible_by_default_at_both_gates" in item
        for item in selected
    )
    assert any("test_common_power_input_control_is_quiet" in item for item in selected)
    assert any(
        "test_named_power_input_peer_policy_is_respected_at_both_gates" in item for item in selected
    )
