"""CLI/MCP parity for declared and rejected assembly variants."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling.hwrepo.evidence import source_state
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DEFAULT_THREE_D_VIEWS,
    ReleaseExportReport,
    ThreeDReport,
)
from tests import test_visualize
from tests.artifact_parity_support import ArtifactParityContext, run_async_test

pytestmark = [pytest.mark.parity_lint, pytest.mark.slow]


@run_async_test
async def test_assembly_variant_export_and_3d_parity(
    artifact_parity: ArtifactParityContext,
) -> None:
    artifact_parity.configure_variants()
    executable = artifact_parity.native_executable()
    before = source_state(artifact_parity.root)
    with patch.dict(
        os.environ, {"PATH": str(executable.parent) + os.pathsep + os.environ.get("PATH", "")}
    ):
        async with Client(
            create_server(artifact_parity.root, allow_checks=True, allow_exports=True),
            mode="legacy",
        ) as client:
            for suffix, variant in (("default", None), ("explicit", "Pilot B")):
                selected = variant or "Pilot A"
                args = () if variant is None else ("--assembly-variant", variant)
                cli_directory = artifact_parity.root / f"build/exports/cli-{suffix}"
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
                    *args,
                )
                mcp_report = await artifact_parity.call(
                    client,
                    "export_project",
                    ReleaseExportReport,
                    {
                        "project_id": test_visualize.PROJECT,
                        "export_id": f"mcp-{suffix}",
                        "runner": "local",
                        "assembly_variant": variant,
                    },
                )
                mcp_directory = artifact_parity.root / f"build/exports/mcp-{suffix}/files"
                assert artifact_parity.export_semantic(
                    cli_report, cli_directory
                ) == artifact_parity.export_semantic(mcp_report, mcp_directory)
                assert mcp_report.assembly_variant == selected
                assert mcp_report.status == "PASS"
                for name in (
                    "gerbers",
                    "position",
                    "bom",
                    "schematic_pdf",
                    "pcb_pdf",
                    "odb",
                    "ipc2581",
                ):
                    argv = mcp_report.commands[name].argv
                    assert argv[argv.index("--variant") + 1] == selected
                for name in ("drill", "board_stats", "ipcd356"):
                    assert "--variant" not in mcp_report.commands[name].argv
                assert source_state(artifact_parity.root) == before

            cli_directory = artifact_parity.root / "build/3d/cli-variant"
            cli_3d = await artifact_parity.cli(
                "kicad_tooling.visualize",
                ThreeDReport,
                "--project",
                test_visualize.PROJECT,
                "--runner",
                "local",
                "--output",
                str(cli_directory),
                "--assembly-variant",
                "Pilot B",
            )
            mcp_3d = await artifact_parity.call(
                client,
                "export_3d",
                ThreeDReport,
                {
                    "project_id": test_visualize.PROJECT,
                    "view_id": "mcp-variant",
                    "runner": "local",
                    "assembly_variant": "Pilot B",
                },
            )
            assert artifact_parity.semantic(cli_3d, cli_directory) == artifact_parity.semantic(
                mcp_3d, Path(mcp_3d.run_directory)
            )
            assert mcp_3d.assembly_variant == "Pilot B"
            assert mcp_3d.models.status == "REVIEW"
            for name in (*DEFAULT_THREE_D_VIEWS, "step", "glb"):
                argv = mcp_3d.commands[name].argv
                assert argv[argv.index("--variant") + 1] == "Pilot B"
            assert source_state(artifact_parity.root) == before


@run_async_test
async def test_unknown_assembly_variant_is_rejected_before_native_export(
    artifact_parity: ArtifactParityContext,
) -> None:
    artifact_parity.configure_variants()
    async with Client(
        create_server(artifact_parity.root, allow_checks=True, allow_exports=True),
        mode="legacy",
    ) as client:
        for index, variant in enumerate(("Missing population", " ")):
            with patch("kicad_tooling.hwrepo.mcp_workflow.selected_cli") as select:
                result = await client.call_tool(
                    "export_project",
                    {
                        "project_id": test_visualize.PROJECT,
                        "export_id": f"invalid-{index}",
                        "runner": "local",
                        "assembly_variant": variant,
                    },
                )
                assert result.is_error
                select.assert_not_called()
                assert not (artifact_parity.root / f"build/exports/invalid-{index}").exists()
                command = await artifact_parity.cli_process(
                    "kicad_tooling.release",
                    "export",
                    "--project",
                    test_visualize.PROJECT,
                    "--cli",
                    "kicad-cli",
                    "--output",
                    str(artifact_parity.root / f"build/exports/cli-invalid-{index}"),
                    "--assembly-variant",
                    variant,
                )
                assert command.returncode == 2, command.stdout + command.stderr
        cli_3d = await artifact_parity.cli(
            "kicad_tooling.visualize",
            ThreeDReport,
            "--project",
            test_visualize.PROJECT,
            "--assembly-variant",
            "Missing population",
            expected_exit=1,
        )
        with patch("kicad_tooling.hwrepo.three_d._run_kicad") as execute:
            mcp_3d = await artifact_parity.call(
                client,
                "export_3d",
                ThreeDReport,
                {
                    "project_id": test_visualize.PROJECT,
                    "view_id": "unknown-3d",
                    "assembly_variant": "Missing population",
                },
            )
            execute.assert_not_called()
        assert artifact_parity.semantic(
            cli_3d, Path(cli_3d.run_directory)
        ) == artifact_parity.semantic(mcp_3d, Path(mcp_3d.run_directory))
        assert mcp_3d.status == "FAIL"
        assert not mcp_3d.artifacts_sha256
