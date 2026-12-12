"""CLI/MCP parity for switching-loop route-map coverage."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_pcb_switching_loop_topology_candidates import RULE_ID
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectTestContract,
)
from tests.design_lint_fixtures.pcb_switching_loop import mapping, routed_mapping
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
]


def test_missing_switching_loop_route_map_matches_cli_and_mcp(tmp_path: Path) -> None:
    """Compare missing-map fault and authored-edge control without native PCB capture."""
    geometry_off = DesignLintRuleOverride(
        rule_id="pcb.switching_loop_geometry",
        mode="off",
        reason="Synthetic parity case isolates map-coverage behavior",
    )
    initial_policy = DesignLintPolicy(
        pcb_switching_loop_map=mapping(),
        rules=(geometry_off,),
    )
    root, native = synthetic_design_lint_project(tmp_path, initial_policy)
    contract_path = root / "projects/controller/tests/contract.json"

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

    for specification, expected_count in ((mapping(), 1), (routed_mapping(), 0)):
        contract = read_model(contract_path, ProjectTestContract)
        policy = DesignLintPolicy(
            pcb_switching_loop_map=specification,
            rules=(geometry_off,),
        )
        write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

        process = run_design_lint_cli(tmp_path, root, native)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli = DesignLintReport.model_validate_json(process.stdout)
        mcp = asyncio.run(inspect_mcp())

        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        assert sum(item.rule_id == RULE_ID for item in cli.findings) == expected_count
        assert cli.pcb_switching_loop.status == "DISABLED"
