"""CLI/MCP parity for source-bound verification history."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.verification_history_models import VerificationHistoryReport
from kicad_tooling.verification_history import main as verification_history_main
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity
from tests.verification_history_support import verification_history_fixtures

pytestmark = [pytest.mark.template_checkout, pytest.mark.parity_lint, pytest.mark.slow]


class _HistoryParity(McpParityHarness):
    async def _case_test_cli_mcp_verification_history_parity(self) -> None:
        baseline, candidate, _, _ = verification_history_fixtures(self.root)
        old = baseline.relative_to(self.root).as_posix()
        new = candidate.relative_to(self.root).as_posix()
        cli = await self.cli(
            "kicad_tooling.verification_history",
            VerificationHistoryReport,
            "--project",
            "controller",
            "--baseline",
            old,
            "--candidate",
            new,
            "--output",
            "build/verification-history/cli",
        )
        arguments = {
            "project_id": "controller",
            "view_id": "mcp",
            "baseline": old,
            "candidate": new,
        }
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue(
                (await client.call_tool("export_verification_history", arguments)).is_error
            )
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "export_verification_history", VerificationHistoryReport, arguments
            )
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )


@pytest.mark.parity_lint
def test_cli_mcp_verification_history_parity() -> None:
    run_mcp_parity(_HistoryParity, "_case_test_cli_mcp_verification_history_parity")


@pytest.mark.parity_lint
def test_verification_history_cli_entrypoint_runs_in_the_test_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "kicad-tooling-verification-history",
            "--root",
            str(root),
            "--project",
            "controller",
            "--baseline",
            baseline.relative_to(root).as_posix(),
            "--candidate",
            candidate.relative_to(root).as_posix(),
            "--output",
            "build/verification-history/in-process",
            "--format",
            "json",
        ],
    )

    assert verification_history_main() == 0

    report = VerificationHistoryReport.model_validate_json(capsys.readouterr().out)
    assert report.project_id == "controller"
    assert (Path(report.output_directory) / "index.html").is_file()
