"""Guard focused collection for unanchored generic power-output peer review."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.generic_peer_power_output_all_open_unanchored"
pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_rule_selector_collects_only_unanchored_generic_power_output_regressions() -> None:
    result = collect_rule_nodes(RULE_ID)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = {line for line in result.stdout.splitlines() if line.startswith("tests/")}

    expected = {
        (
            "tests/test_connector_generic_power_output_all_open_unanchored.py::"
            "test_unanchored_generic_power_output_open_everywhere_is_an_opt_in_review_candidate"
        ),
        (
            "tests/test_design_lint_determinism_connector_generic_power_output_all_open_unanchored.py::"
            "test_unanchored_peer_fault_and_control_are_hashseed_stable"
        ),
        (
            "tests/test_design_lint_mcp_parity_connector_generic_power_output_all_open_unanchored.py::"
            "test_unanchored_power_output_matches_between_cli_and_mcp"
        ),
        (
            "tests/test_connector_generic_power_output_all_open_unanchored_native.py::"
            "test_native_unanchored_generic_power_output_fault_and_control_repeat[controller-10.0.0]"
        ),
        (
            "tests/test_connector_generic_power_output_all_open_unanchored_native.py::"
            "test_native_unanchored_generic_power_output_fault_and_control_repeat[raspberry-pi-status-led-10.0.5]"
        ),
        (
            "tests/test_verify_connector_generic_power_output_all_open_unanchored.py::"
            "test_unanchored_peer_open_is_visible_through_project_gates[fault-verify]"
        ),
    }
    allowed_modules = {
        "tests/test_connector_generic_power_output_all_open_unanchored.py",
        "tests/test_connector_generic_power_output_all_open_unanchored_native.py",
        "tests/test_design_lint_determinism_connector_generic_power_output_all_open_unanchored.py",
        "tests/test_design_lint_mcp_parity_connector_generic_power_output_all_open_unanchored.py",
        "tests/test_verify_connector_generic_power_output_all_open_unanchored.py",
    }

    assert expected <= selected
    assert all(item.split("::", 1)[0] in allowed_modules for item in selected)
