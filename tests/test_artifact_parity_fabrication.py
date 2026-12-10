"""Actual CLI/MCP artifact parity with explicitly synthetic native payloads.

The external fake KiCad executable exercises command adapters and file handling;
its tiny payloads establish no physical, geometry or manufacturing validity.
"""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ReleaseExportReport,
)
from kicad_tooling.hwrepo.project_configuration_sources import capture_project_configuration_by_id
from tests import test_visualize
from tests.artifact_parity_test_support import ArtifactParitySupport
from tests.support import captured_source_state


class NativeFabricationParityTests(ArtifactParitySupport):
    @pytest.mark.parity_lint
    async def test_native_fabrication_export_parity(self) -> None:
        executable = self.native_executable()
        before = captured_source_state(self.root)
        configuration_identity = capture_project_configuration_by_id(
            self.root, test_visualize.PROJECT
        ).identity
        board = self.root / test_visualize.BOARD
        original_board = board.read_bytes()
        with patch.dict(
            os.environ, {"PATH": str(executable.parent) + os.pathsep + os.environ.get("PATH", "")}
        ):
            async with Client(
                create_server(self.root, allow_checks=True, allow_exports=True), mode="legacy"
            ) as client:
                for suffix, failing, mutating in (
                    ("good", False, False),
                    ("failed", True, False),
                    ("mutated", False, True),
                ):
                    with (
                        self.subTest(scenario=suffix),
                        patch.dict(
                            os.environ,
                            {
                                "PARITY_FAILED_EXPORT": "1" if failing else "0",
                                "PARITY_MUTATE_SOURCE": "1" if mutating else "0",
                            },
                        ),
                    ):
                        cli_directory = self.root / f"build/exports/cli-{suffix}"
                        mcp_directory = self.root / f"build/exports/mcp-{suffix}/files"
                        cli = await self.cli(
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
                            self.assertNotEqual(board.read_bytes(), original_board)
                            board.write_bytes(original_board)
                        mcp = await self.call(
                            client,
                            "export_project",
                            ReleaseExportReport,
                            {
                                "project_id": test_visualize.PROJECT,
                                "export_id": f"mcp-{suffix}",
                                "runner": "local",
                            },
                        )
                        self.assertEqual(mcp.status, "FAIL" if failing or mutating else "PASS")
                        self.assertEqual(cli.schema_version, "2")
                        self.assertEqual(mcp.schema_version, "2")
                        self.assertEqual(cli.project_configuration_identity, configuration_identity)
                        self.assertEqual(mcp.project_configuration_identity, configuration_identity)
                        self.assertEqual(cli.source, mcp.source)
                        self.assertEqual(mcp.source, before)
                        self.assertEqual(set(cli.artifacts_sha256), set(mcp.artifacts_sha256))
                        self.assertEqual(
                            self.export_semantic(cli, cli_directory),
                            self.export_semantic(mcp, mcp_directory),
                        )
                        for name in (
                            "fabrication/board.drl",
                            "assembly/positions.csv",
                            "assembly/bom.csv",
                            "assembly/purchasing-bom.csv",
                        ):
                            self.assertEqual(
                                (cli_directory / name).read_bytes(),
                                (mcp_directory / name).read_bytes(),
                            )
                        if failing:
                            self.assertEqual(mcp.commands["gerbers"].returncode, 17)
                            self.assertIn(
                                "Synthetic Gerber command failure", mcp.commands["gerbers"].stderr
                            )
                            self.assertFalse((mcp_directory / "fabrication/board.gbr").exists())
                        else:
                            self.assertEqual(
                                (cli_directory / "fabrication/board.gbr").read_bytes(),
                                (mcp_directory / "fabrication/board.gbr").read_bytes(),
                            )
                        if mutating:
                            self.assertNotEqual(board.read_bytes(), original_board)
                            self.assertTrue(
                                all(command.returncode == 0 for command in mcp.commands.values())
                            )
                            board.write_bytes(original_board)
                        self.assertEqual(captured_source_state(self.root), before)
