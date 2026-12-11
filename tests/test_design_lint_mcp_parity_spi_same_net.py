"""CLI/MCP parity for source-bound SPI same-net reviews."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from tests.design_lint_fixtures.spi_shared_chip_select import spi_shared_chip_select_netlist
from tests.design_lint_fixtures.spi_shared_data_outputs import spi_shared_data_output_netlist
from tests.synthetic_design_lint_parity import run_synthetic_design_lint_mcp_parity

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

CHIP_SELECT_RULE_ID: DesignLintRuleId = "bus.spi_chip_select_inputs_share_net"
DATA_OUTPUT_RULE_ID: DesignLintRuleId = "bus.spi_data_outputs_share_net"


@pytest.mark.design_lint_rule(rule_id=CHIP_SELECT_RULE_ID)
def test_spi_shared_chip_select_review_cli_mcp_parity(tmp_path: Path) -> None:
    findings = run_synthetic_design_lint_mcp_parity(
        tmp_path,
        CHIP_SELECT_RULE_ID,
        spi_shared_chip_select_netlist(),
    )

    assert len(findings) == 1
    assert findings[0].subject == "U2, U3: SPI chip-select inputs share SPI_CS0"
    assert findings[0].evidence["pins"] == ("U2.1", "U3.1")


@pytest.mark.design_lint_rule(rule_id=DATA_OUTPUT_RULE_ID)
def test_spi_shared_data_output_review_cli_mcp_parity(tmp_path: Path) -> None:
    findings = run_synthetic_design_lint_mcp_parity(
        tmp_path,
        DATA_OUTPUT_RULE_ID,
        spi_shared_data_output_netlist(),
    )

    assert len(findings) == 1
    assert findings[0].subject == "U2, U3: SPI data-output pins share SPI_MISO"
    assert findings[0].evidence["pins"] == ("U2.1", "U3.1")
