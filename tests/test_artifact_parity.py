"""Actual CLI/MCP artifact parity with explicitly synthetic native payloads.

The external fake KiCad executable exercises command adapters and file handling;
its tiny payloads establish no physical, geometry or manufacturing validity.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DEFAULT_THREE_D_VIEWS,
    ReleaseExportReport,
    ReleasePackageReport,
    ReleaseReadinessReport,
    ThreeDReport,
)
from tests import test_visualize
from tests.artifact_parity_test_support import ArtifactParitySupport
from tests.support import captured_source_state


class ArtifactParityTests(ArtifactParitySupport):
    @pytest.mark.parity_lint
    async def test_release_readiness_and_archive_lifecycle_parity(self) -> None:
        fixture = self.fixture
        cli_ready = await self.cli(
            "kicad_tooling.release",
            ReleaseReadinessReport,
            "check",
            "--manifest",
            fixture.manifest_name,
        )
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp_ready = await self.call(
                client, "check_release", ReleaseReadinessReport, {"manifest": fixture.manifest_name}
            )
            self.assertEqual(cli_ready, mcp_ready)
            self.assertEqual(mcp_ready.status, "PASS")
            self.assertEqual(mcp_ready.source, fixture.source)
            self.assertFalse(mcp_ready.build_authorized)
            cli_archive = self.root / "build/packages/cli-review.zip"
            mcp_archive = self.root / "build/packages/mcp-review.zip"
            cli_package = await self.cli(
                "kicad_tooling.release",
                ReleasePackageReport,
                "package",
                "--manifest",
                fixture.manifest_name,
                "--output",
                str(cli_archive),
            )
            mcp_package = await self.call(
                client,
                "package_release",
                ReleasePackageReport,
                {
                    "manifest": fixture.manifest_name,
                    "package_id": "mcp-review",
                },
            )
            self.assertEqual(cli_package.package_sha256, digest(cli_archive))
            self.assertEqual(mcp_package.package_sha256, digest(mcp_archive))
            # ZIP container timestamps can differ. Every decompressed member,
            # including Git bundle, source binding and payload digests, must match.
            self.assertEqual(self.archive_members(cli_archive), self.archive_members(mcp_archive))
            self.assertEqual(self.archive_metadata(cli_archive), self.archive_metadata(mcp_archive))
            self.assertEqual(
                cli_package.model_copy(
                    update={"package": "<archive>", "package_sha256": "<zip-container>"}
                ),
                mcp_package.model_copy(
                    update={"package": "<archive>", "package_sha256": "<zip-container>"}
                ),
            )
            for archive in (cli_archive, mcp_archive):
                with self.subTest(archive=archive.name):
                    cli_verified = await self.cli(
                        "kicad_tooling.release",
                        ReleasePackageReport,
                        "verify",
                        "--archive",
                        str(archive),
                    )
                    mcp_verified = await self.call(
                        client,
                        "verify_package",
                        ReleasePackageReport,
                        {
                            "archive": archive.relative_to(self.root).as_posix(),
                        },
                    )
                    self.assertEqual(cli_verified, mcp_verified)
                    self.assertEqual(mcp_verified.status, "PASS")
                    self.assertFalse(mcp_verified.build_authorized)
                    self.assertIsNone(mcp_verified.restored_to)
            cli_destination = self.root / "build/restores/cli-review"
            cli_destination.parent.mkdir(parents=True)
            cli_restored = await self.cli(
                "kicad_tooling.release",
                ReleasePackageReport,
                "restore",
                "--archive",
                str(mcp_archive),
                "--destination",
                str(cli_destination),
            )
            mcp_restored = await self.call(
                client,
                "restore_package",
                ReleasePackageReport,
                {
                    "archive": mcp_archive.relative_to(self.root).as_posix(),
                    "restore_id": "mcp-review",
                },
            )
            self.assertEqual(
                cli_restored.model_copy(update={"restored_to": "<restore>"}),
                mcp_restored.model_copy(update={"restored_to": "<restore>"}),
            )
            mcp_destination = self.root / "build/restores/mcp-review"
            self.assertEqual(cli_restored.restored_to, str(cli_destination))
            self.assertEqual(mcp_restored.restored_to, str(mcp_destination))
            self.assertEqual(captured_source_state(cli_destination), fixture.source)
            self.assertEqual(captured_source_state(mcp_destination), fixture.source)
            for name, content in self.archive_members(mcp_archive).items():
                if name.startswith("payload/"):
                    relative = name.removeprefix("payload/")
                    self.assertEqual((cli_destination / relative).read_bytes(), content)
                    self.assertEqual((mcp_destination / relative).read_bytes(), content)

            changed = self.root / fixture.config.required_inputs[0]
            changed.write_bytes(changed.read_bytes() + b"\n")
            cli_stale = await self.cli(
                "kicad_tooling.release",
                ReleaseReadinessReport,
                "check",
                "--manifest",
                fixture.manifest_name,
                expected_exit=1,
            )
            mcp_stale = await self.call(
                client, "check_release", ReleaseReadinessReport, {"manifest": fixture.manifest_name}
            )
            self.assertEqual(cli_stale, mcp_stale)
            self.assertEqual(mcp_stale.status, "FAIL")
            self.assertTrue(mcp_stale.issues)
            cli_denied = await self.cli_process(
                "kicad_tooling.release",
                "package",
                "--manifest",
                fixture.manifest_name,
                "--output",
                str(self.root / "build/packages/cli-stale.zip"),
            )
            mcp_denied = await client.call_tool(
                "package_release",
                {
                    "manifest": fixture.manifest_name,
                    "package_id": "mcp-stale",
                },
            )
            self.assertEqual(cli_denied.returncode, 2)
            self.assertTrue(mcp_denied.is_error)
            self.assertIn("Release is not ready", cli_denied.stderr)
            self.assertIn("Release is not ready", str(mcp_denied.content))
            self.assertFalse((self.root / "build/packages/cli-stale.zip").exists())
            self.assertFalse((self.root / "build/packages/mcp-stale.zip").exists())

    @pytest.mark.parity_lint
    async def test_failed_restore_is_a_transport_error_and_writes_no_destination(self) -> None:
        archive = self.root / "build/broken-restore.zip"
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_text("incomplete download", encoding="utf-8")
        cli_destination = self.root / "build/restores/cli-broken"
        cli_destination.parent.mkdir(parents=True, exist_ok=True)

        cli_result = await self.cli_process(
            "kicad_tooling.release",
            "restore",
            "--archive",
            str(archive),
            "--destination",
            str(cli_destination),
        )
        self.assertEqual(cli_result.returncode, 2)
        self.assertEqual(cli_result.stdout, "")
        self.assertIn("File is not a zip file", cli_result.stderr)
        self.assertFalse(cli_destination.exists())

        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp_result = await client.call_tool(
                "restore_package",
                {"archive": "build/broken-restore.zip", "restore_id": "mcp-broken"},
            )
        self.assertTrue(mcp_result.is_error)
        self.assertIsNone(mcp_result.structured_content)
        self.assertIn("File is not a zip file", str(mcp_result.content))
        self.assertFalse((self.root / "build/restores/mcp-broken").exists())

    @pytest.mark.parity_lint
    async def test_3d_export_parity(self) -> None:
        executable = self.native_executable()
        before = captured_source_state(self.root)
        with patch.dict(
            os.environ, {"PATH": str(executable.parent) + os.pathsep + os.environ.get("PATH", "")}
        ):
            async with Client(
                create_server(self.root, allow_checks=True, allow_exports=True), mode="legacy"
            ) as client:
                for invalid in (False, True):
                    with (
                        self.subTest(invalid_image=invalid),
                        patch.dict(
                            os.environ,
                            {"PARITY_INVALID_IMAGE": "1" if invalid else "0"},
                        ),
                    ):
                        cli_directory = self.root / (
                            "build/3d/cli-invalid" if invalid else "build/3d/cli-good"
                        )
                        cli = await self.cli(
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
                        mcp = await self.call(
                            client,
                            "export_3d",
                            ThreeDReport,
                            {
                                "project_id": test_visualize.PROJECT,
                                "runner": "local",
                                "view_id": "mcp-invalid" if invalid else "mcp-good",
                            },
                        )
                        mcp_directory = Path(mcp.run_directory)
                        self.assertEqual(
                            self.semantic(cli, cli_directory), self.semantic(mcp, mcp_directory)
                        )
                        self.assertEqual(mcp.status, "FAIL" if invalid else "PASS")
                        self.assertEqual(mcp.runner, "local")
                        self.assertEqual(mcp.models.status, "REVIEW")
                        self.assertFalse(mcp.build_authorized)
                        self.assertEqual(cli.artifacts_sha256, mcp.artifacts_sha256)
                        for name, expected in mcp.artifacts_sha256.items():
                            self.assertEqual(digest(cli_directory / name), expected)
                            self.assertEqual(digest(mcp_directory / name), expected)
                            self.assertEqual(
                                (cli_directory / name).read_bytes(),
                                (mcp_directory / name).read_bytes(),
                            )
                        if invalid:
                            self.assertFalse(mcp.artifacts_sha256)
                            self.assertEqual(set(mcp.commands), {"version", "top"})
                        else:
                            expected_files = {f"{view}.png" for view in DEFAULT_THREE_D_VIEWS}
                            expected_files.update({"board.step", "board.glb", "index.html"})
                            self.assertTrue(expected_files <= set(mcp.artifacts_sha256))
                        self.assertEqual(captured_source_state(self.root), before)

                views = ("back", "angled-90")
                cli_directory = self.root / "build/3d/cli-selected"
                cli_args = (
                    "--project",
                    test_visualize.PROJECT,
                    "--runner",
                    "local",
                    "--output",
                    str(cli_directory),
                    *tuple(item for view in views for item in ("--view", view)),
                )
                cli_selected = await self.cli("kicad_tooling.visualize", ThreeDReport, *cli_args)
                mcp_selected = await self.call(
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
                self.assertEqual(
                    self.semantic(cli_selected, cli_directory),
                    self.semantic(mcp_selected, selected_directory),
                )
                self.assertTrue(
                    {"back.png", "angled-90.png", "board.step", "board.glb", "index.html"}
                    <= set(mcp_selected.artifacts_sha256)
                )
                self.assertEqual(captured_source_state(self.root), before)

    def configure_variants(self) -> None:
        project = self.root / test_visualize.BOARD.replace(".kicad_pcb", ".kicad_pro")
        data = json.loads(project.read_text())
        data.setdefault("schematic", {})["variants"] = [{"name": "Pilot A"}, {"name": "Pilot B"}]
        project.write_text(json.dumps(data), encoding="utf-8")
        manifest = project.parent.parent / "project.json"
        data = json.loads(manifest.read_text())
        data["release_exports"]["assembly_variant"] = "Pilot A"
        data["release_exports"]["supplier_formats"] = ["odb", "ipc2581", "ipcd356"]
        manifest.write_text(json.dumps(data), encoding="utf-8")
        self.fixture.git(
            "-c",
            "user.name=Test fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qam",
            "Synthetic variant configuration",
        )

    @pytest.mark.parity_lint
    async def test_assembly_variant_export_and_3d_parity(self) -> None:
        self.configure_variants()
        executable = self.native_executable()
        before = captured_source_state(self.root)
        with patch.dict(
            os.environ, {"PATH": str(executable.parent) + os.pathsep + os.environ.get("PATH", "")}
        ):
            async with Client(
                create_server(self.root, allow_checks=True, allow_exports=True), mode="legacy"
            ) as client:
                for suffix, variant in (("default", None), ("explicit", "Pilot B")):
                    with self.subTest(variant=variant):
                        selected = variant or "Pilot A"
                        args = () if variant is None else ("--assembly-variant", variant)
                        cli_directory = self.root / f"build/exports/cli-{suffix}"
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
                            *args,
                        )
                        mcp = await self.call(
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
                        mcp_directory = self.root / f"build/exports/mcp-{suffix}/files"
                        self.assertEqual(
                            self.export_semantic(cli, cli_directory),
                            self.export_semantic(mcp, mcp_directory),
                        )
                        self.assertEqual(mcp.assembly_variant, selected)
                        self.assertEqual(mcp.status, "PASS")
                        for name in (
                            "gerbers",
                            "position",
                            "bom",
                            "schematic_pdf",
                            "pcb_pdf",
                            "odb",
                            "ipc2581",
                        ):
                            argv = mcp.commands[name].argv
                            self.assertEqual(argv[argv.index("--variant") + 1], selected)
                        for name in ("drill", "board_stats", "ipcd356"):
                            self.assertNotIn("--variant", mcp.commands[name].argv)
                        self.assertEqual(captured_source_state(self.root), before)
                cli_directory = self.root / "build/3d/cli-variant"
                cli_3d = await self.cli(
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
                mcp_3d = await self.call(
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
                self.assertEqual(
                    self.semantic(cli_3d, cli_directory),
                    self.semantic(mcp_3d, Path(mcp_3d.run_directory)),
                )
                self.assertEqual(mcp_3d.assembly_variant, "Pilot B")
                self.assertEqual(mcp_3d.models.status, "REVIEW")
                for name in (*DEFAULT_THREE_D_VIEWS, "step", "glb"):
                    argv = mcp_3d.commands[name].argv
                    self.assertEqual(argv[argv.index("--variant") + 1], "Pilot B")
                self.assertEqual(captured_source_state(self.root), before)

    async def test_unknown_assembly_variant_is_rejected_before_native_export(self) -> None:
        self.configure_variants()
        async with Client(
            create_server(self.root, allow_checks=True, allow_exports=True), mode="legacy"
        ) as client:
            for index, variant in enumerate(("Missing population", " ")):
                with (
                    self.subTest(variant=variant),
                    patch("kicad_tooling.hwrepo.mcp_release_workflow.selected_cli") as select,
                ):
                    result = await client.call_tool(
                        "export_project",
                        {
                            "project_id": test_visualize.PROJECT,
                            "export_id": f"invalid-{index}",
                            "runner": "local",
                            "assembly_variant": variant,
                        },
                    )
                    self.assertTrue(result.is_error)
                    select.assert_not_called()
                    self.assertFalse((self.root / f"build/exports/invalid-{index}").exists())
                    command = await self.cli_process(
                        "kicad_tooling.release",
                        "export",
                        "--project",
                        test_visualize.PROJECT,
                        "--cli",
                        "kicad-cli",
                        "--output",
                        str(self.root / f"build/exports/cli-invalid-{index}"),
                        "--assembly-variant",
                        variant,
                    )
                    self.assertEqual(command.returncode, 2, command.stdout + command.stderr)
            cli_3d = await self.cli(
                "kicad_tooling.visualize",
                ThreeDReport,
                "--project",
                test_visualize.PROJECT,
                "--assembly-variant",
                "Missing population",
                expected_exit=1,
            )
            with patch("kicad_tooling.hwrepo.three_d._run_kicad") as execute:
                mcp_3d = await self.call(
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
            self.assertEqual(
                self.semantic(cli_3d, Path(cli_3d.run_directory)),
                self.semantic(mcp_3d, Path(mcp_3d.run_directory)),
            )
            self.assertEqual(mcp_3d.status, "FAIL")
            self.assertFalse(mcp_3d.artifacts_sha256)
