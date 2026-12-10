"""CLI/MCP parity for synthetic fabrication exports and review evidence."""

from __future__ import annotations

import json
import os
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling.hwrepo.evidence import source_state
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import ReleaseExportReport
from tests import test_visualize
from tests.artifact_parity_support import ArtifactParityContext, run_async_test

pytestmark = [pytest.mark.parity_lint, pytest.mark.slow]


@run_async_test
async def test_native_fabrication_export_parity(
    artifact_parity: ArtifactParityContext,
) -> None:
    executable = artifact_parity.native_executable()
    manifest_path = (
        artifact_parity.root / f"examples/projects/{test_visualize.PROJECT}/project.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["release_exports"]["fabrication_drill_review"] = True
    manifest["release_exports"]["fabrication_copper_review"] = True
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    artifact_parity.fixture.git(
        "-c",
        "user.name=Scaffold test fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-qam",
        "Enable synthetic fabrication drill review",
    )
    before = source_state(artifact_parity.root)
    board = artifact_parity.root / test_visualize.BOARD
    original_board = board.read_bytes()
    with patch.dict(
        os.environ, {"PATH": str(executable.parent) + os.pathsep + os.environ.get("PATH", "")}
    ):
        async with Client(
            create_server(artifact_parity.root, allow_checks=True, allow_exports=True),
            mode="legacy",
        ) as client:
            for suffix, failing, mutating in (
                ("good", False, False),
                ("failed", True, False),
                ("mutated", False, True),
            ):
                with patch.dict(
                    os.environ,
                    {
                        "PARITY_FAILED_EXPORT": "1" if failing else "0",
                        "PARITY_MUTATE_SOURCE": "1" if mutating else "0",
                    },
                ):
                    cli_directory = artifact_parity.root / f"build/exports/cli-{suffix}"
                    mcp_directory = artifact_parity.root / f"build/exports/mcp-{suffix}/files"
                    cli_report = await artifact_parity.cli(
                        "kicad_tooling.release",
                        ReleaseExportReport,
                        "export",
                        "--project",
                        test_visualize.PROJECT,
                        "--cli",
                        str(executable),
                        "--output",
                        str(cli_directory),
                        expected_exit=int(failing or mutating),
                    )
                    if mutating:
                        assert board.read_bytes() != original_board
                        board.write_bytes(original_board)
                    mcp_report = await artifact_parity.call(
                        client,
                        "export_project",
                        ReleaseExportReport,
                        {
                            "project_id": test_visualize.PROJECT,
                            "export_id": f"mcp-{suffix}",
                            "runner": "local",
                        },
                    )
                    assert mcp_report.status == ("FAIL" if failing or mutating else "PASS")
                    assert cli_report.fabrication_drill_review is not None
                    assert (
                        cli_report.fabrication_drill_review == mcp_report.fabrication_drill_review
                    )
                    assert mcp_report.fabrication_drill_review is not None
                    assert mcp_report.fabrication_drill_review.status == "REVIEW"
                    assert cli_report.fabrication_copper_review is not None
                    assert (
                        cli_report.fabrication_copper_review == mcp_report.fabrication_copper_review
                    )
                    assert mcp_report.fabrication_copper_review is not None
                    assert mcp_report.fabrication_copper_review.status == "REVIEW"
                    assert cli_report.source == mcp_report.source == before
                    assert set(cli_report.artifacts_sha256) == set(mcp_report.artifacts_sha256)
                    assert artifact_parity.export_semantic(
                        cli_report, cli_directory
                    ) == artifact_parity.export_semantic(mcp_report, mcp_directory)
                    for name in (
                        "fabrication/board.drl",
                        "fabrication/board.d356",
                        "assembly/positions.csv",
                        "assembly/bom.csv",
                        "assembly/purchasing-bom.csv",
                    ):
                        assert (cli_directory / name).read_bytes() == (
                            mcp_directory / name
                        ).read_bytes()
                    if failing:
                        assert mcp_report.commands["gerbers"].returncode == 17
                        assert (
                            "Synthetic Gerber command failure"
                            in mcp_report.commands["gerbers"].stderr
                        )
                        assert not (mcp_directory / "fabrication/board.gbr").exists()
                    else:
                        assert (cli_directory / "fabrication/board.gbr").read_bytes() == (
                            mcp_directory / "fabrication/board.gbr"
                        ).read_bytes()
                    if mutating:
                        assert board.read_bytes() != original_board
                        assert all(
                            command.returncode == 0 for command in mcp_report.commands.values()
                        )
                        board.write_bytes(original_board)
                    assert source_state(artifact_parity.root) == before
