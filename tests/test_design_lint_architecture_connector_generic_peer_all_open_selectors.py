"""Keep generic all-open peer project-gate cases discoverable by rule selector."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_connector_generic_peer_all_open_cases import (
    CONNECTOR_GENERIC_PEER_ALL_OPEN_RULE_NODE_CASES,
)
from tests.design_lint_rule_selector_support import collect_rule_nodes

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


@pytest.mark.rule_gate_integrity
def test_rule_selector_collects_generic_peer_project_gate_fault_controls_and_policy() -> None:
    result = collect_rule_nodes(
        "connector.generic_peer_pin_all_open",
        test_paths=("tests/test_verify_connector_generic_peer_pin_all_open.py",),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for _, expected_node in CONNECTOR_GENERIC_PEER_ALL_OPEN_RULE_NODE_CASES:
        assert expected_node in result.stdout
