"""Keep mapped power-path project and native regressions rule-selectable."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "power.mapped_series_path_mismatch"
GATE_PATH = "tests/test_verify_mapped_series_power_path.py"
DIRECT_PATH = "tests/test_power_paths.py"
NATIVE_PATH = "tests/test_power_path_native_fixture_lane.py"
TAG_PATH = "tests/test_lint_tag_selection_mapped_power_path.py"
IDENTITY_PATH = "tests/test_verify_power_path_element_identity.py"
BYPASS_PATH = "tests/test_verify_power_path_forbidden_bypass.py"
BYPASS_PARITY = "tests/test_design_lint_mcp_parity_power_forbidden_bypass.py"
CHAIN_PATH = "tests/test_verify_power_path_resistive_chains.py"
CHAIN_PARITY = "tests/test_design_lint_mcp_parity_power_resistive_chains.py"
RESISTIVE_PATH = "tests/test_verify_power_path_resistive_bypass.py"
RESISTIVE_PARITY = "tests/test_design_lint_mcp_parity_power_resistive_bypass.py"
PARITY_PATH = "tests/test_design_lint_mcp_parity_power_element_identity.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.rule_gate_integrity
def test_selector_collects_project_gate_faults_controls_and_native_fixture() -> None:
    result = collect_rule_nodes(
        RULE_ID,
        test_paths=(
            GATE_PATH,
            DIRECT_PATH,
            NATIVE_PATH,
            TAG_PATH,
            IDENTITY_PATH,
            PARITY_PATH,
            BYPASS_PATH,
            BYPASS_PARITY,
            RESISTIVE_PATH,
            RESISTIVE_PARITY,
            CHAIN_PATH,
            CHAIN_PARITY,
        ),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{GATE_PATH}::test_mapped_power_path_mismatch_reaches_project_gates[verify]",
        (
            f"{GATE_PATH}::test_project_policy_controls_mapped_power_path_finding["
            "exact-ignore-check_all]"
        ),
        (
            f"{GATE_PATH}::test_satisfied_series_path_controls_remain_quiet["
            "fitted-bead-and-fuse-control-verify]"
        ),
        (
            f"{GATE_PATH}::test_populated_identity_and_ordering_faults_remain_visible["
            "dnp-bead-check_all]"
        ),
        (
            f"{DIRECT_PATH}::test_missing_endpoint_element_dnp_identity_and_bypass_faults_are_reported["
            "open-element]"
        ),
        f"{TAG_PATH}::test_mapped_power_path_tag_requires_its_native_fixture",
        f"{CHAIN_PATH}::test_resistive_chain_reaches_project_gates[two-part-check_all]",
        f"{CHAIN_PARITY}::test_resistive_chain_matches_between_cli_and_mcp[two-part]",
        f"{RESISTIVE_PATH}::test_resistive_bypass_reaches_project_gates[low-resistance-check_all]",
        f"{RESISTIVE_PARITY}::test_resistive_bypass_matches_between_cli_and_mcp[low-resistance]",
        f"{BYPASS_PATH}::test_forbidden_bypass_reaches_project_gates[fitted-bypass-check_all]",
        f"{BYPASS_PARITY}::test_forbidden_bypass_matches_between_cli_and_mcp[fitted-bypass]",
        f"{IDENTITY_PATH}::test_element_identity_reaches_project_gates[changed-part-check_all]",
        f"{PARITY_PATH}::test_power_element_identity_matches_between_cli_and_mcp[changed-part]",
        f"{IDENTITY_PATH}::test_endpoint_value_reaches_project_gates[changed-load-value-check_all]",
        f"{PARITY_PATH}::test_endpoint_value_matches_between_cli_and_mcp[changed-load-value]",
        f"{IDENTITY_PATH}::test_element_signature_reaches_project_gates[changed-function-check_all]",
        f"{PARITY_PATH}::test_element_signature_matches_between_cli_and_mcp[changed-function]",
    ):
        assert expected_node in result.stdout
