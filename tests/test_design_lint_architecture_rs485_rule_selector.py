"""Keep RS-485 peer assignment lint selection tied to its focused regressions."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]

RULE_ID = "bus.rs485_peer_assignment_divergence"
EXPECTED_NODES = {
    "tests/test_rs485_peer_assignment_divergence.py::test_shared_a_line_with_split_b_assignments_is_reviewed",
    "tests/test_rs485_peer_assignment_divergence.py::test_shared_b_line_with_split_a_assignments_is_reviewed",
    "tests/test_rs485_peer_assignment_divergence.py::test_common_and_separate_pair_assignments_are_controls",
    "tests/test_rs485_peer_assignment_divergence.py::test_dnp_incomplete_identity_and_ambiguous_pins_are_skipped",
    "tests/test_rs485_peer_assignment_divergence.py::test_review_policy_off_block_and_exact_ignore_are_project_configurable",
    "tests/test_rs485_peer_assignment_divergence.py::test_input_reordering_keeps_evidence_and_fingerprint_stable",
    "tests/test_design_lint_mcp_parity_rs485_peer_assignment.py::test_rs485_peer_assignment_findings_match_cli_and_mcp",
    "tests/test_rs485_peer_assignment_native_fixture_lane.py::test_native_rs485_peer_assignment_fault_and_control[controller-10.0.0]",
    "tests/test_rs485_peer_assignment_native_fixture_lane.py::test_native_rs485_peer_assignment_fault_and_control[raspberry-pi-status-led-10.0.5]",
}


@pytest.mark.rule_gate_integrity
def test_rs485_peer_assignment_rule_selects_its_exact_fault_and_control_cases() -> None:
    result = collect_rule_nodes(
        RULE_ID,
        test_paths=(
            "tests/test_rs485_peer_assignment_divergence.py",
            "tests/test_design_lint_mcp_parity_rs485_peer_assignment.py",
            "tests/test_rs485_peer_assignment_native_fixture_lane.py",
            "tests/test_power_paths.py",
        ),
    )
    assert result.returncode == 0, result.stdout + result.stderr

    selected = {
        line
        for line in result.stdout.splitlines()
        if line.startswith(
            (
                "tests/test_rs485_peer_assignment_divergence.py::",
                "tests/test_design_lint_mcp_parity_rs485_peer_assignment.py::",
                "tests/test_rs485_peer_assignment_native_fixture_lane.py::",
            )
        )
    }
    assert selected == EXPECTED_NODES
    assert "tests/test_power_paths.py::" not in result.stdout
