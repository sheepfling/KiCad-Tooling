"""Guard focused collection for unanchored generic power-output peer review."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.generic_peer_power_output_open_outlier_unanchored"
pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_rule_selector_collects_only_unanchored_generic_power_output_regressions() -> None:
    result = collect_rule_nodes(RULE_ID)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = {line for line in result.stdout.splitlines() if line.startswith("tests/")}

    expected = {
        (
            "tests/test_connector_generic_power_output_open_outlier_unanchored.py::"
            "test_partial_open_unanchored_power_output_peers_emit_default_off_review_cue"
        ),
        (
            "tests/test_connector_generic_power_output_open_outlier_unanchored.py::"
            "test_unanchored_partial_open_output_peer_controls_are_quiet[all-open]"
        ),
        (
            "tests/test_connector_generic_power_output_open_outlier_unanchored.py::"
            "test_unanchored_evidence_and_fingerprint_are_stable_under_mapping_order"
        ),
        (
            "tests/test_connector_generic_power_output_open_outlier_unanchored.py::"
            "test_block_and_exact_fingerprint_ignore_are_project_policy_choices"
        ),
        (
            "tests/test_design_lint_mcp_parity_connector_generic_power_output_open_outlier_unanchored.py::"
            "test_unanchored_partial_open_power_output_matches_between_cli_and_mcp"
        ),
        (
            "tests/test_connector_generic_power_output_open_outlier_unanchored_native.py::"
            "test_native_unanchored_generic_power_output_open_outlier_fault_and_control_repeat[controller-10.0.0]"
        ),
        (
            "tests/test_connector_generic_power_output_open_outlier_unanchored_native.py::"
            "test_native_unanchored_generic_power_output_open_outlier_fault_and_control_repeat[raspberry-pi-status-led-10.0.5]"
        ),
        (
            "tests/test_verify_connector_generic_power_output_open_outlier_unanchored.py::"
            "test_unanchored_peer_open_is_visible_through_project_gates[fault-verify]"
        ),
        (
            "tests/test_verify_connector_generic_power_output_open_outlier_unanchored.py::"
            "test_project_policy_controls_unanchored_peer_open_at_both_gates[catalog-default-off-verify]"
        ),
    }
    allowed_modules = {
        "tests/test_connector_generic_power_output_open_outlier_unanchored.py",
        "tests/test_connector_generic_power_output_open_outlier_unanchored_native.py",
        "tests/test_design_lint_mcp_parity_connector_generic_power_output_open_outlier_unanchored.py",
        "tests/test_verify_connector_generic_power_output_open_outlier_unanchored.py",
    }

    assert expected <= selected
    assert all(item.split("::", 1)[0] in allowed_modules for item in selected)
