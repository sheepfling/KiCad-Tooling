"""CLI/MCP parity for saved release-readiness and history views."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.release_readiness_view import capture_release_readiness
from kicad_tooling.hwrepo.release_readiness_view_models import ReleaseReadinessViewReport
from kicad_tooling.hwrepo.verification_history_models import VerificationHistoryReport
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity
from tests.release_readiness_view_support import _matching_overview, _release

pytestmark = [pytest.mark.template_checkout, pytest.mark.parity_lint, pytest.mark.slow]


class _ReadinessParity(McpParityHarness):
    async def _case_test_cli_mcp_release_readiness_view_parity(self) -> None:
        manifest = _release(self.root).relative_to(self.root).as_posix()
        cli = await self.cli(
            "kicad_tooling.release_readiness_view",
            ReleaseReadinessViewReport,
            "--manifest",
            manifest,
            "--output",
            "build/release-readiness-view/cli",
        )
        arguments = {"manifest": manifest, "view_id": "mcp"}
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue(
                (await client.call_tool("export_release_readiness_view", arguments)).is_error
            )
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "export_release_readiness_view", ReleaseReadinessViewReport, arguments
            )
        self.receipt_equal(cli, mcp, "output_directory")

    async def _case_test_cli_mcp_history_readiness_parity(self) -> None:
        manifest = _release(self.root)
        before = _matching_overview(self.root, "history-before")
        after = _matching_overview(self.root, "history-after")
        captured = capture_release_readiness(
            self.root, manifest, Path("build/release-readiness-view/history")
        )
        receipt = Path(captured.output_directory) / "readiness.json"
        selected = {
            "baseline": before.relative_to(self.root).as_posix(),
            "candidate": after.relative_to(self.root).as_posix(),
            "baseline_release": manifest.relative_to(self.root).as_posix(),
            "candidate_release": manifest.relative_to(self.root).as_posix(),
            "baseline_readiness": receipt.relative_to(self.root).as_posix(),
            "candidate_readiness": receipt.relative_to(self.root).as_posix(),
        }
        cli_args = ["--project", "controller"]
        for key, value in selected.items():
            cli_args.extend((f"--{key.replace('_', '-')}", value))
        cli = await self.cli(
            "kicad_tooling.verification_history",
            VerificationHistoryReport,
            *cli_args,
            "--output",
            "build/verification-history/readiness-cli",
        )
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client,
                "export_verification_history",
                VerificationHistoryReport,
                {"project_id": "controller", "view_id": "readiness-mcp", **selected},
            )
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertTrue(cli.readiness_change.comparison_available)


@pytest.mark.parity_lint
def test_cli_mcp_release_readiness_view_parity() -> None:
    run_mcp_parity(_ReadinessParity, "_case_test_cli_mcp_release_readiness_view_parity")


@pytest.mark.parity_lint
def test_cli_mcp_history_readiness_parity() -> None:
    run_mcp_parity(_ReadinessParity, "_case_test_cli_mcp_history_readiness_parity")
