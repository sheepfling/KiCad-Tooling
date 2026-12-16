"""Keep open-drain alert project-gate regressions in the focused selector."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "power.open_drain_alert_input_pullup_voltage_review"
GATE_PATH = "tests/test_verify_open_drain_alert_voltage.py"
DIRECT_PATH = "tests/test_open_drain_alert_voltage.py"
PARITY_PATH = "tests/test_design_lint_mcp_parity_open_drain_control_voltage.py"
NATIVE_PATH = "tests/test_open_drain_control_voltage_native_fixture_lane.py"
TAG_PATH = "tests/test_lint_tag_selection_open_drain_alert_voltage.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_selector_collects_gate_faults_controls_parity_and_native_fixtures() -> None:
    result = collect_rule_nodes(
        RULE_ID,
        test_paths=(GATE_PATH, DIRECT_PATH, PARITY_PATH, NATIVE_PATH, TAG_PATH),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{GATE_PATH}::test_alert_pullup_voltage_fault_reaches_source_bound_project_gates[verify]",
        f"{GATE_PATH}::test_project_policy_controls_open_drain_alert_voltage_review[exact-ignore-check_all]",
        f"{GATE_PATH}::test_unsupported_or_equal_alert_controls_stay_quiet_through_project_gates[equal-rail-labels-verify]",
        f"{DIRECT_PATH}::test_alert_pullup_voltage_difference_adds_a_distinct_review",
        f"{PARITY_PATH}::test_open_drain_alert_fault_and_control_match_cli_mcp",
        f"{NATIVE_PATH}::test_native_open_drain_voltage_fault_controls[controller-kicad-10.0.0]",
        f"{NATIVE_PATH}::test_native_open_drain_voltage_fault_controls[raspberry-pi-status-led-kicad-10.0.5]",
        f"{TAG_PATH}::test_open_drain_alert_tag_requires_its_native_fixture",
    ):
        assert expected_node in result.stdout
