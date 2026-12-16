"""Guard focused connector scope singleton gate and native collection."""

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.return_supply_scope_singleton"
GATE = "tests/test_verify_connector_scope_singleton.py"
TAG = "tests/test_lint_tag_selection_connector_scope_singleton.py"
NATIVE = "tests/test_connector_mixed_interface_return_native_lane.py"
PARITY = "tests/test_design_lint_mcp_parity_connector_scope_singleton.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_rule_selector_collects_scope_gate_and_native_cases() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(GATE, TAG, NATIVE, PARITY))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected in (
        f"{GATE}::test_singleton_scope_reaches_project_gates[verify]",
        f"{GATE}::test_scope_controls_are_quiet[shared-scope-check_all]",
        f"{GATE}::test_project_policy_controls_scope_review[exact-ignore-verify]",
        f"{TAG}::test_lint_tag_selects_scope_singleton_native_fixture",
    ):
        assert expected in result.stdout
    assert (
        f"{NATIVE}::test_native_mixed_interface_returns_are_source_bound_and_repeatable[10.0.0-"
        in result.stdout
    )
    assert (
        f"{PARITY}::test_scope_singleton_matches_between_cli_and_mcp[incomplete-control]"
        in result.stdout
    )
