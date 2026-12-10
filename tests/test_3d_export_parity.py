"""CLI/MCP parity for synthetic PCB 3D exports."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling.hwrepo.evidence import digest, source_state
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DEFAULT_THREE_D_VIEWS, ThreeDReport
from tests import test_visualize
from tests.artifact_parity_support import ArtifactParityContext, run_async_test

pytestmark = [pytest.mark.parity_lint, pytest.mark.slow]


@run_async_test
async def test_3d_export_parity(artifact_parity: ArtifactParityContext) -> None:
    executable = artifact_parity.native_executable()
    before = source_state(artifact_parity.root)
    with patch.dict(
        os.environ, {"PATH": str(executable.parent) + os.pathsep + os.environ.get("PATH", "")}
    ):
        async with Client(
            create_server(artifact_parity.root, allow_checks=True, allow_exports=True),
            mode="legacy",
        ) as client:
            for invalid in (False, True):
                with patch.dict(os.environ, {"PARITY_INVALID_IMAGE": "1" if invalid else "0"}):
                    cli_directory = artifact_parity.root / (
                        "build/3d/cli-invalid" if invalid else "build/3d/cli-good"
                    )
                    cli_report = await artifact_parity.cli(
                        "kicad_tooling.visualize",
                        ThreeDReport,
                        "--project",
                        test_visualize.PROJECT,
                        "--runner",
                        "local",
                        "--output",
                        str(cli_directory),
                        expected_exit=int(invalid),
                    )
                    mcp_report = await artifact_parity.call(
                        client,
                        "export_3d",
                        ThreeDReport,
                        {
                            "project_id": test_visualize.PROJECT,
                            "runner": "local",
                            "view_id": "mcp-invalid" if invalid else "mcp-good",
                        },
                    )
                    mcp_directory = Path(mcp_report.run_directory)
                    assert artifact_parity.semantic(
                        cli_report, cli_directory
                    ) == artifact_parity.semantic(mcp_report, mcp_directory)
                    assert mcp_report.status == ("FAIL" if invalid else "PASS")
                    assert mcp_report.runner == "local"
                    assert mcp_report.models.status == "REVIEW"
                    assert not mcp_report.build_authorized
                    assert cli_report.artifacts_sha256 == mcp_report.artifacts_sha256
                    for name, expected in mcp_report.artifacts_sha256.items():
                        assert digest(cli_directory / name) == expected
                        assert digest(mcp_directory / name) == expected
                        assert (cli_directory / name).read_bytes() == (
                            mcp_directory / name
                        ).read_bytes()
                    if invalid:
                        assert not mcp_report.artifacts_sha256
                        assert set(mcp_report.commands) == {"version", "top"}
                    else:
                        expected_files = {f"{view}.png" for view in DEFAULT_THREE_D_VIEWS}
                        expected_files.update({"board.step", "board.glb", "index.html"})
                        assert expected_files <= set(mcp_report.artifacts_sha256)
                    assert source_state(artifact_parity.root) == before

            views = ("back", "angled-90")
            cli_directory = artifact_parity.root / "build/3d/cli-selected"
            cli_args = (
                "--project",
                test_visualize.PROJECT,
                "--runner",
                "local",
                "--output",
                str(cli_directory),
                *tuple(item for view in views for item in ("--view", view)),
            )
            cli_selected = await artifact_parity.cli(
                "kicad_tooling.visualize", ThreeDReport, *cli_args
            )
            mcp_selected = await artifact_parity.call(
                client,
                "export_3d",
                ThreeDReport,
                {
                    "project_id": test_visualize.PROJECT,
                    "runner": "local",
                    "view_id": "mcp-selected",
                    "views": list(views),
                },
            )
            selected_directory = Path(mcp_selected.run_directory)
            assert artifact_parity.semantic(
                cli_selected, cli_directory
            ) == artifact_parity.semantic(mcp_selected, selected_directory)
            assert {
                "back.png",
                "angled-90.png",
                "board.step",
                "board.glb",
                "index.html",
            } <= set(mcp_selected.artifacts_sha256)
            assert source_state(artifact_parity.root) == before
