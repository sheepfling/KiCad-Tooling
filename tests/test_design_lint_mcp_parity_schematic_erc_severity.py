"""CLI/MCP parity for source-bound core native ERC suppression findings."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.mcp_parity_support import (
    parity_design_lint_policy,
    semantic_design_lint_report,
)
from tests.synthetic_design_lint_project import (
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


@pytest.mark.parametrize("severity", ("ignore", "warning", "exclusion", "matrix"))
def test_core_erc_check_finding_matches_cli_and_mcp(tmp_path: Path, severity: str) -> None:
    matrix = [[0] * 12 for _ in range(12)]
    matrix[8][8] = 1
    settings = (
        {"erc": {"pin_map": matrix}}
        if severity == "matrix"
        else {"erc": {"erc_exclusions": [["power_pin_not_driven|1|2|id|aux", "review"]]}}
        if severity == "exclusion"
        else {"erc": {"rule_severities": {"power_pin_not_driven": severity}}}
    )
    root, native = synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(DesignLintPolicy()),
        project_settings_source=json.dumps(settings),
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
    assert mcp_report.status == "REVIEW", mcp_report.issues
    rule_id = (
        "schematic.core_pin_conflict_relaxed"
        if severity == "matrix"
        else "schematic.erc_exclusion_present"
        if severity == "exclusion"
        else f"schematic.core_erc_check_{'ignored' if severity == 'ignore' else 'warning'}"
    )
    finding = next(item for item in mcp_report.findings if item.rule_id == rule_id)
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence["source_sha256"] == (
        mcp_report.source_hashes["projects/controller/kicad/controller.kicad_pro"],
    )
    assert finding.evidence["kicad_version"] == ("10.0.5",)
