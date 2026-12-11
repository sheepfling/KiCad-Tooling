"""CLI/MCP parity for source-bound RS-485 unconnected-pair findings."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.design_lint_fixtures.rs485_unconnected_data_pins import (
    rs485_unconnected_data_netlist,
)
from tests.design_lint_fixtures.rs485_unconnected_line_pin import rs485_unconnected_line_netlist
from tests.synthetic_design_lint_parity import run_synthetic_design_lint_mcp_parity

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

DATA_RULE_ID = "bus.rs485_unconnected_data_pin"
LINE_RULE_ID = "bus.rs485_unconnected_line_pin"


@pytest.mark.design_lint_rule(rule_id=DATA_RULE_ID)
def test_rs485_unconnected_data_pair_cli_mcp_parity(tmp_path: Path) -> None:
    findings = run_synthetic_design_lint_mcp_parity(
        tmp_path,
        DATA_RULE_ID,
        rs485_unconnected_data_netlist(),
    )

    assert len(findings) == 1
    assert findings[0].subject == "U1.2: R"
    assert findings[0].evidence["paired_net"] == ("HOST_TX",)


@pytest.mark.design_lint_rule(rule_id=LINE_RULE_ID)
def test_rs485_unconnected_line_pair_cli_mcp_parity(tmp_path: Path) -> None:
    findings = run_synthetic_design_lint_mcp_parity(
        tmp_path,
        LINE_RULE_ID,
        rs485_unconnected_line_netlist(),
    )

    assert len(findings) == 1
    assert findings[0].subject == "U1.1: RS-485 A bus-line function is open"
    assert findings[0].evidence["paired_net"] == ("RS485_B",)
