"""Guard focused mapped supply-domain gate and native collection."""

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.mapped_supply_domains_share_net"
GATE = "tests/test_verify_connector_mapped_supply_domains.py"
TAG = "tests/test_lint_tag_selection_connector_supply_domains.py"
NATIVE = "tests/test_ci_hosted_connector_returns.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_rule_selector_collects_supply_domain_gate_and_native_cases() -> None:
    result = collect_rule_nodes(RULE_ID, test_paths=(GATE, TAG, NATIVE))
    assert result.returncode == 0, result.stdout + result.stderr
    for expected in (
        f"{GATE}::test_shared_distinct_supply_domains_reach_project_gates[verify]",
        f"{GATE}::test_valid_supply_domain_controls_are_quiet[same-domain-check_all]",
        f"{GATE}::test_project_policy_controls_mapped_supply_domain_review[exact-ignore-verify]",
        f"{TAG}::test_lint_tag_selects_mapped_supply_domains_native_fixture",
        f"{NATIVE}::test_mapped_supply_domains_shared_net_fault[10.0.0]",
    ):
        assert expected in result.stdout
