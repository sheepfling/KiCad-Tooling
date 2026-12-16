"""CLI and MCP parity for power-input-only net review."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, ValidationSummary
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.power_input_output import power_input_output_netlist
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

RULE_ID = "component.power_input_output_same_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_power_input_output_matches_cli_and_mcp(tmp_path: Path):
    root, summary_path = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    summary = read_model(summary_path, ValidationSummary)
    netlist = summary_path.parent / "netlist.xml"

    async def inspect_mcp():
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": summary_path.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    for shared, count in ((True, 1), (False, 0)):
        observed = power_input_output_netlist(shared=shared)
        netlist.write_text(peer_pin_netlist_xml(observed), encoding="utf-8")
        write_model(
            summary_path,
            summary.model_copy(
                update={
                    "artifacts_sha256": {**summary.artifacts_sha256, "netlist.xml": digest(netlist)}
                }
            ),
        )
        process = run_design_lint_cli(tmp_path, root, summary_path)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli = DesignLintReport.model_validate_json(process.stdout)
        mcp = asyncio.run(inspect_mcp())
        assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
        assert sum(f.rule_id == RULE_ID for f in cli.findings) == count
