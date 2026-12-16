"""CLI/MCP parity for project-authored regulator-feedback requirements."""

from __future__ import annotations

import pytest

from tests.mcp_parity_support import run_mcp_parity
from tests.test_design_lint_mcp_parity_analog import _DesignLintMcpParityAnalogCases

RULE_ID = "power.regulator_feedback_mismatch"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_regulator_feedback_map_parity() -> None:
    run_mcp_parity(_DesignLintMcpParityAnalogCases, "_case_test_regulator_feedback_map_parity")
