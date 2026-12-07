"""CLI/MCP parity for source-bound I3C COM named-rail context."""

from __future__ import annotations

import pytest

from tests.contextual_com_parity_support import source_bound_com_named_rail_cli_mcp_parity
from tests.design_lint_fixtures.i3c_signal_named_rail import i3c_signal_named_rail_netlist
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
]

RULE_ID = "bus.i3c_signal_on_named_rail"


class _DesignLintMcpParityI3cCases(McpParityHarness):
    async def _case_i3c_com_power_symbol_cli_mcp_parity(self) -> None:
        report = await source_bound_com_named_rail_cli_mcp_parity(
            self,
            rule_id=RULE_ID,
            observed=i3c_signal_named_rail_netlist(
                sda_net="COM",
                scl_net="I3C1_SCL_BUS",
            ),
            fixture_directory="i3c-com-global-power-symbol",
            reason="Exercise synthetic I3C SDA on a net with a global COM power symbol.",
        )
        findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
        self.assertEqual(
            tuple(item.subject for item in findings),
            ("U1.1: I3C SDA on return-like net COM",),
        )
        self.assertEqual(findings[0].evidence["contextual_power_symbol_name"], ("COM",))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_i3c_com_power_symbol_cli_mcp_parity() -> None:
    run_mcp_parity(
        _DesignLintMcpParityI3cCases,
        "_case_i3c_com_power_symbol_cli_mcp_parity",
    )
