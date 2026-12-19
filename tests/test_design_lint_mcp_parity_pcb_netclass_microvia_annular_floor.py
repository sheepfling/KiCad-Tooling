"""Net-class via annular floor reviews reach both public surfaces."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.mcp_server import create_server
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_microvia_annular_width_below_minimum"),
]


def test_netclass_microvia_annular_floor_matches_cli_and_mcp(tmp_path: Path) -> None:
    settings = '{"net_settings":{"classes":[{"name":"Default","microvia_diameter":0.35,"microvia_drill":0.3}]},"board":{"design_settings":{"rules":{"min_via_annular_width":0.05}}}}'
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy()), project_settings_source=settings
    )
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode == 1, process.stderr + process.stdout
    cli = parse_model_text(process.stdout, DesignLintReport)

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect())
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert any(
        item.rule_id == "pcb.netclass_microvia_annular_width_below_minimum" for item in mcp.findings
    )
