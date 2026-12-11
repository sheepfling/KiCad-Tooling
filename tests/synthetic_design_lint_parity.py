"""CLI/MCP parity harness for tooling-owned synthetic design-lint inputs."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintFinding,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)


def run_synthetic_design_lint_mcp_parity(
    tmp_path: Path,
    rule_id: DesignLintRuleId,
    observed: NetlistContract,
) -> tuple[DesignLintFinding, ...]:
    """Run one enabled synthetic finding through CLI and MCP and compare outputs."""
    policy = parity_design_lint_policy(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=rule_id,
                    mode="review",
                    reason="Check CLI/MCP agreement on a synthetic design-lint finding.",
                ),
            )
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_synthetic_netlist(native, contract_netlist_xml(observed))
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode == 1, process.stderr + process.stdout
    cli = parse_model_text(process.stdout, DesignLintReport)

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

    mcp = asyncio.run(inspect_mcp())
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    cli_findings = tuple(item for item in cli.findings if item.rule_id == rule_id)
    mcp_findings = tuple(item for item in mcp.findings if item.rule_id == rule_id)
    assert cli_findings == mcp_findings
    return cli_findings
