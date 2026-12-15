"""CLI/MCP parity for project-authored copper-to-edge minimum coverage."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from kicad_tooling.hwrepo.pcb_copper_edge_clearance_minimum_models import (
    PcbCopperEdgeClearanceMinimumMap,
)
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

RULE_ID = "pcb.copper_edge_clearance_minimum_underconfigured"
SETTINGS = (
    Path(__file__).parent
    / "fixtures/design_lint/pcb-copper-edge-clearance-minimum/underconfigured.kicad_pro"
)
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_authored_copper_edge_minimum_matches_cli_and_mcp(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        pcb_copper_edge_clearance_minimum_map=PcbCopperEdgeClearanceMinimumMap(
            basis="Synthetic reviewed copper-to-edge fabrication capability",
            minimum_copper_edge_clearance_nm=300_000,
        )
    )
    root, native = synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(policy),
        project_settings_source=SETTINGS.read_text(encoding="utf-8"),
    )
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode == 1, process.stderr + process.stdout
    cli_report = parse_model_text(process.stdout, DesignLintReport)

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

    mcp_report = asyncio.run(inspect_mcp())

    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    findings = tuple(item for item in mcp_report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    assert findings[0].mode == "review"
    assert findings[0].disposition == "OPEN"
    assert findings[0].evidence["configured_minimum_copper_edge_clearance_nm"] == ("200000",)
