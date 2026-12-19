"""Verify net-class assignment review on both public surfaces."""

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
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_assignment_net_unobserved"),
]


def test_netclass_net_matches_cli_and_mcp(tmp_path: Path) -> None:
    settings = '{"net_settings":{"netclass_assignments":{"OLD":["Default"]}}}'
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy()), project_settings_source=settings
    )
    install_synthetic_netlist(
        native,
        '<export><components><comp ref="R1"><value>1k</value>'
        '<footprint>Synthetic:R</footprint><libsource lib="Synthetic" part="R"/>'
        '</comp></components><libparts><libpart lib="Synthetic" part="R"><pins>'
        '<pin num="1" name="A" type="passive"/></pins></libpart></libparts>'
        '<nets><net code="1" name="DATA"><node ref="R1" pin="1"/></net></nets></export>',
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
    assert any(item.rule_id == "pcb.netclass_assignment_net_unobserved" for item in mcp.findings)
