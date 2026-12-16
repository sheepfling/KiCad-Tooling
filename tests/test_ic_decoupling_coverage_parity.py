"""CLI and MCP agree on mapped IC supply-pin coverage."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map
from tests.design_lint_fixtures.ic_decoupling_coverage import ic_decoupling_supply_netlist
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="power.ic_decoupling_pin_unreviewed"),
]


def test_ic_decoupling_coverage_parity(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(ic_decoupling_map=ic_decoupling_map())
    )
    install_synthetic_netlist(native, contract_netlist_xml(ic_decoupling_supply_netlist()))

    async def exercise() -> None:
        async with Client(create_server(root), mode="legacy") as client:
            process = run_design_lint_cli(tmp_path, root, native)
            assert process.returncode in {0, 1}, process.stderr + process.stdout
            cli = DesignLintReport.model_validate_json(process.stdout)
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            mcp = DesignLintReport.model_validate_json(json.dumps(result.structured_content))
            assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
            assert any(
                item.rule_id == "power.ic_decoupling_pin_unreviewed" for item in mcp.findings
            )

    asyncio.run(exercise())
