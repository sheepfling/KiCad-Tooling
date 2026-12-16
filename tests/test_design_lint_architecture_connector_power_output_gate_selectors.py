"""Guard focused collection for generic connector power-output gates."""

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.unconnected_power_output"
GATE = "tests/test_verify_connector_unconnected_power_output.py"
DIRECT = "tests/test_connector_unconnected_power_output.py"
PARITY = "tests/test_design_lint_mcp_parity_connector_power_output.py"
TAG = "tests/test_lint_tag_selection_connector_unconnected_power_output.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_rule_selector_collects_output_gate_fault_controls_and_tag() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(GATE, DIRECT, PARITY, TAG))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected in (
        f"{GATE}::test_open_generic_power_outputs_reach_both_project_gates[verify]",
        f"{GATE}::test_assigned_generic_power_outputs_are_quiet_gate_controls[check_all]",
        f"{GATE}::test_project_policy_controls_open_power_outputs_at_both_gates[exact-ignore-check_all]",
        f"{DIRECT}::test_generic_connector_power_output_fault_and_control_on_pinned_native_versions",
        f"{PARITY}::test_generic_connector_power_output_review_cli_mcp_parity",
        f"{TAG}::test_lint_tag_selects_connector_power_output_native_fixture",
    ):
        assert expected in result.stdout
