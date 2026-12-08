"""Protect focused rule gates from broad shared native fixture lanes."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.architecture,
    pytest.mark.connector_lint,
]

_RULE_ID = "connector.peer_pin_assignment_divergence"
_BROAD_CONNECTOR_LANE = (
    "tests.test_ci_hosted_connector_returns.test_peer_pin_assignments_and_offboard_scope"
)


@pytest.mark.rule_gate_integrity
def test_peer_divergence_gate_keeps_focused_fault_and_control_fixtures() -> None:
    """Keep rule-specific gates from expanding into the full connector matrix."""
    rules = {rule.rule_id: rule for rule in rule_catalog().rules}
    rule = rules[_RULE_ID]
    fault_fixtures = set(rule.fault_fixtures)
    control_fixtures = set(rule.valid_control_fixtures)

    assert (
        "tests.test_connector_split_return_peers."
        "test_missing_return_function_metadata_does_not_hide_split_peer_assignments"
    ) in fault_fixtures
    assert (
        "tests.test_connector_split_return_peers."
        "test_missing_return_function_metadata_with_common_assignments_is_a_control"
    ) in control_fixtures
    native_fixture = (
        "tests.test_connector_split_return_peers_native."
        "test_native_four_peer_db9_split_returns_review_and_common_returns_clear"
    )
    assert native_fixture in fault_fixtures
    assert native_fixture in control_fixtures
    scoped_peer_fixture = (
        "tests.test_connector_peer_scope."
        "test_peer_assignment_groups_scope_generic_pins_but_keep_return_review_global"
    )
    assert scoped_peer_fixture in fault_fixtures
    assert scoped_peer_fixture in control_fixtures
    assert _BROAD_CONNECTOR_LANE not in fault_fixtures
    assert _BROAD_CONNECTOR_LANE not in control_fixtures
