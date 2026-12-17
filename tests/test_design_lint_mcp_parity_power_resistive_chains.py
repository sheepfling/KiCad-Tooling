"""CLI and MCP agree on explicitly opt-in resistive power bridges."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)
from tests.test_power_path_resistive_chains import chain_map, chain_netlist

RULE_ID = "power.mapped_series_path_mismatch"
pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("value, bypass", (("1", False), ("0R5", True), ("unknown", True)))
def test_resistive_chain_matches_between_cli_and_mcp(tmp_path: Path, value: str, bypass: bool):
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy(power_path_map=chain_map()))
    )
    install_synthetic_netlist(native, contract_netlist_xml(chain_netlist(second_value=value)))
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(
        asyncio.run(inspect_mcp())
    )
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert len(findings) == int(bypass)
    if bypass and value == "unknown":
        assert any("unknown resistance" in issue for issue in findings[0].evidence["issues"])
    elif bypass:
        assert any(
            "R9 → R10 is a 1 ohm resistor chain" in issue
            for issue in findings[0].evidence["issues"]
        )
