"""CLI/MCP parity for regulator passive-map coverage prompts."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID = "power.regulator_passive_topology_map_coverage_missing"
FEEDBACK_MAP_COVERAGE_RULE_ID = "power.regulator_feedback_map_coverage_missing"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_feedback_passive_coverage_prompt_matches_cli_and_mcp(tmp_path: Path) -> None:
    policy = DesignLintPolicy(regulator_feedback_map=regulator_feedback_map())
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(regulator_netlist()))

    async def exercise() -> None:
        async with Client(create_server(root), mode="legacy") as client:
            process = run_design_lint_cli(tmp_path, root, native)
            assert process.returncode in {0, 1}, process.stderr + process.stdout
            cli = DesignLintReport.model_validate_json(process.stdout)
            response = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not response.is_error
            assert response.structured_content is not None
            mcp = DesignLintReport.model_validate_json(json.dumps(response.structured_content))

            assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
            assert process.returncode == (0 if cli.status == "PASS" else 1)
            assert any(item.rule_id == RULE_ID for item in mcp.findings)

    asyncio.run(exercise())


@pytest.mark.design_lint_rule(rule_id=FEEDBACK_MAP_COVERAGE_RULE_ID)
def test_unconfigured_feedback_map_prompt_matches_cli_and_mcp(tmp_path: Path) -> None:
    policy = DesignLintPolicy()
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(regulator_netlist()))

    async def exercise() -> None:
        async with Client(create_server(root), mode="legacy") as client:
            process = run_design_lint_cli(tmp_path, root, native)
            assert process.returncode == 1, process.stderr + process.stdout
            cli = DesignLintReport.model_validate_json(process.stdout)
            response = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not response.is_error
            assert response.structured_content is not None
            mcp = DesignLintReport.model_validate_json(json.dumps(response.structured_content))

            assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
            assert process.returncode == (0 if cli.status == "PASS" else 1)
            finding = next(
                item for item in mcp.findings if item.rule_id == FEEDBACK_MAP_COVERAGE_RULE_ID
            )
            assert finding.mode == "review"

    asyncio.run(exercise())
