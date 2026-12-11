"""CLI/MCP parity for source-bound USB D+/D- same-net review."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from tests.design_lint_fixtures.usb_data_same_net import usb_data_same_net_netlist
from tests.synthetic_design_lint_parity import run_synthetic_design_lint_mcp_parity

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID: DesignLintRuleId = "bus.usb_dp_dm_same_net"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_usb_data_same_net_review_cli_mcp_parity(tmp_path: Path) -> None:
    findings = run_synthetic_design_lint_mcp_parity(
        tmp_path,
        RULE_ID,
        usb_data_same_net_netlist(),
    )

    assert len(findings) == 1
    assert findings[0].subject == "U1: USB data port unindexed D+/D- pins share USB_SHARED"
    assert findings[0].evidence["USB_port_group"] == ("unindexed",)
    assert findings[0].evidence["D+_pin"] == ("U1.1",)
    assert findings[0].evidence["D-_pin"] == ("U1.2",)
