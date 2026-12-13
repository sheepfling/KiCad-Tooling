"""CLI/MCP parity for channel-aware SPI chip-select review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport, DesignLintRuleOverride
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.spi_unconnected_chip_select import (
    spi_unconnected_chip_select_netlist,
)
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

RULE_ID = "bus.spi_unconnected_chip_select"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_spi_unconnected_chip_select_fault_and_control_match_cli_and_mcp(tmp_path: Path) -> None:
    policy = parity_design_lint_policy(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Compare the source-bound SPI chip-select review on both surfaces.",
                ),
            )
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    for source, expected_subject in (
        (spi_unconnected_chip_select_netlist(), "U1.1: SPI1_NSS"),
        (
            spi_unconnected_chip_select_netlist(open_pins=("U1.1", "U1.2", "U1.3", "U1.4")),
            None,
        ),
    ):
        install_synthetic_netlist(native, peer_pin_netlist_xml(source))
        process = run_design_lint_cli(tmp_path, root, native)
        cli = parse_model_text(process.stdout, DesignLintReport)
        mcp = asyncio.run(inspect_mcp())
        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        cli_findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
        mcp_findings = tuple(item for item in mcp.findings if item.rule_id == RULE_ID)
        assert cli_findings == mcp_findings
        assert tuple(item.subject for item in cli_findings) == (
            () if expected_subject is None else (expected_subject,)
        )
