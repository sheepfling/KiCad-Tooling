"""Exercise the board-only service through the CLI and MCP adapters."""

import asyncio
import json
import subprocess
import sys
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.mcp_server import create_server
from tests.test_design_lint_board_only_inspection import board_only_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]


def test_board_only_cli_mcp_parity(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    process = subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "kicad_tooling.design_lint",
            "--root",
            str(root),
            "--project",
            "controller",
            "--native-summary",
            str(summary),
            "--format",
            "json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert process.returncode == 1, process.stderr
    cli = DesignLintReport.model_validate_json(process.stdout)

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": summary.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect())
    assert cli.status == "REVIEW"
    assert cli == mcp
