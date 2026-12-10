"""Exercise the shared surface inventory through both public transports."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import ToolSurfaceReport
from tests.mcp_test_support import McpTestCase, snapshot
from tests.support import SOURCE_ROOT

pytestmark = [pytest.mark.parity_lint, pytest.mark.slow, pytest.mark.template_checkout]


class SurfaceInventoryCliMcpParityTests(McpTestCase):
    async def test_cli_and_mcp_inventory_reports_match(self) -> None:
        before = snapshot(self.root)
        cli = await asyncio.to_thread(
            subprocess.run,
            (
                sys.executable,
                "-I",
                "-B",
                "-m",
                "kicad_tooling.surface",
                "--root",
                str(self.root),
                "--format",
                "json",
                "--require-live-mcp",
            ),
            cwd=SOURCE_ROOT,
            capture_output=True,
            check=False,
        )
        cli_report = ToolSurfaceReport.model_validate_json(cli.stdout)
        self.assertEqual(
            cli.returncode,
            0,
            f"status={cli_report.status}; issues={cli_report.issues}; "
            f"stderr={cli.stderr.decode('utf-8')}",
        )

        async with Client(create_server(self.root), mode="legacy") as client:
            result = await client.call_tool("inspect_tool_surfaces")

        self.assertFalse(result.is_error, result.content)
        self.assertIsNotNone(result.structured_content)
        mcp_report = ToolSurfaceReport.model_validate_json(json.dumps(result.structured_content))
        self.assertEqual(mcp_report.mcp_verification, "LIVE")
        self.assertEqual(mcp_report, cli_report)
        self.assertEqual(snapshot(self.root), before)
