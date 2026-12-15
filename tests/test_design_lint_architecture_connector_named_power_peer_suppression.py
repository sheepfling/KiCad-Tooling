"""Keep named-power peer suppression regressions in both focused rule selectors."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_connector_named_power_peer_suppression_cases import (
    NAMED_POWER_PEER_SUPPRESSION_RULE_NODE_CASES,
)
from tests.design_lint_rule_selector_support import collect_rule_nodes

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


@pytest.mark.rule_gate_integrity
def test_both_named_power_rules_select_the_peer_suppression_regressions() -> None:
    rule_ids = tuple(
        sorted({rule_id for rule_id, _ in NAMED_POWER_PEER_SUPPRESSION_RULE_NODE_CASES})
    )
    result = collect_rule_nodes(
        rule_ids,
        test_paths=("tests/test_connector_named_power_peer_duplicate_suppression.py",),
    )

    assert result.returncode == 0, result.stdout + result.stderr
    for _, expected_node in NAMED_POWER_PEER_SUPPRESSION_RULE_NODE_CASES:
        assert expected_node in result.stdout
