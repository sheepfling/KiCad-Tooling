"""Guard focused stateful connector contact gate and native collection."""

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.stateful_contact_topology_mismatch"
GATE = "tests/test_verify_connector_stateful_contacts.py"
TAG = "tests/test_lint_tag_selection_connector_stateful_contacts.py"
NATIVE = "tests/test_connector_stateful_contacts.py"
PARITY = "tests/test_design_lint_mcp_parity_connector_stateful_contacts.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_rule_selector_collects_stateful_gate_and_native_cases() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(GATE, TAG, NATIVE, PARITY))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected in (
        f"{GATE}::test_shorted_stateful_contacts_reach_project_gates[verify]",
        f"{GATE}::test_stateful_contact_controls_are_quiet[distinct-contacts-check_all]",
        f"{GATE}::test_stateful_contact_project_policy[exact-ignore-verify]",
        f"{TAG}::test_lint_tag_selects_stateful_contact_native_fixture",
    ):
        assert expected in result.stdout
    assert (
        f"{NATIVE}::test_native_stateful_contact_fault_and_control_are_repeatable[controller-10.0.0"
        in result.stdout
    )
    assert (
        f"{PARITY}::test_stateful_contact_rule_matches_between_cli_and_mcp[stale-map]"
        in result.stdout
    )
