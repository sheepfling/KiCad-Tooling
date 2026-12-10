"""Exercise MCP workflow policy with real fixtures and explicitly synthetic native evidence."""

from __future__ import annotations

import json
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo import exports, releasing
from kicad_tooling.hwrepo import mcp_workflow as workflow
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CommandEvidence,
    ReleaseExportReport,
)
from kicad_tooling.hwrepo.project_configuration_sources import capture_project_configuration_by_id
from kicad_tooling.hwrepo.release_contract_models import EvidenceFile
from kicad_tooling.hwrepo.source_state_models import (
    SourceState,
    SourceStateCaptureResult,
    SourceStateCaptureStatus,
)
from tests.mcp_workflow_support import McpWorkflowFixture, runner_report

pytestmark = pytest.mark.slow


class McpReleaseWorkflowTests(McpWorkflowFixture):
    def test_container_dependency_symlink_fails_before_any_export_write(self) -> None:
        outside = self.root.parent / "external-deps"
        outside.mkdir()
        (self.root / "build").mkdir()
        try:
            (self.root / "build/release-deps").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable")
        with (
            patch("kicad_tooling.hwrepo.mcp_release_workflow.selected_cli", return_value=None),
            patch("kicad_tooling.hwrepo.mcp_release_workflow.run_command") as run,
            self.assertRaisesRegex(ValueError, "Linked"),
        ):
            workflow.export_project(self.root, "arduino-uno-status-led", "linked-deps", "container")
        run.assert_not_called()
        self.assertFalse((self.root / "build/exports").exists())
        self.assertEqual(list(outside.iterdir()), [])

    def test_container_export_handoff_carries_expected_source_commit(self) -> None:
        sources = capture_project_configuration_by_id(self.root, "arduino-uno-status-led")
        source = workflow.clean_source(self.root)
        output = self.root / "build/exports/container-export/files"
        completed = subprocess.CompletedProcess(("docker", "run"), 0, "", "")

        with patch(
            "kicad_tooling.hwrepo.release_native_runner.subprocess.run",
            return_value=completed,
        ) as run:
            releasing.run_native(
                self.root,
                sources.project,
                output,
                None,
                Path("build/release-deps/container-export"),
                export_only=True,
                project_configuration_sources=sources,
                expected_source_commit=source.commit,
            )

        argv = run.call_args.args[0]
        expected_index = argv.index("--expected-source-commit") + 1
        self.assertEqual(argv[expected_index], source.commit)
        self.assertIn("--expected-source-commit", argv)

    def test_export_checks_settings_clean_source_and_fresh_paths(self) -> None:
        with patch("kicad_tooling.hwrepo.mcp_release_workflow.selected_cli") as runner:
            with self.assertRaisesRegex(ValueError, "release_exports"):
                workflow.export_project(self.root, "controller", "missing-settings")
            (self.root / "README.md").write_text("Changed\n")
            with self.assertRaisesRegex(ValueError, "clean checkout"):
                workflow.export_project(self.root, "arduino-uno-status-led", "dirty")
            runner.assert_not_called()

    def test_export_executes_real_exporter_with_explicit_synthetic_native_outputs(self) -> None:
        def execute(argv, root, output, name):
            if name == "gerbers":
                (output / "fabrication/board.gbr").write_text("Synthetic Gerber")
            elif name == "drill":
                (output / "fabrication/board.drl").write_text("Synthetic drill")
            elif name == "position":
                (output / "assembly/positions.csv").write_text("Ref,PosX,PosY\nR1,0,0\n")
            elif name == "bom":
                (output / "assembly/bom.csv").write_text(
                    "Reference,Value,Footprint,PartID,DNP\n"
                    f"R1,1k,Resistor_SMD:R_0805_2012Metric,{part_id},\n"
                )
            elif name in {"schematic_pdf", "pcb_pdf"}:
                (
                    output / "review" / ("schematic.pdf" if name == "schematic_pdf" else "pcb.pdf")
                ).write_bytes(b"%PDF-1.5\nSynthetic review packet\n")
            elif name == "board_stats":
                (output / "review/board-stats.json").write_text("{}\n")
            command = CommandEvidence(
                argv=argv,
                started_utc="2026-01-01T00:00:00Z",
                returncode=0,
                stdout="10.0.5\n" if name == "version" else "",
            )
            write_model(output / f"{name}.command.json", command)
            return command

        # Read the real catalog identity rather than inventing accepted sourcing data.
        catalog = json.loads((self.root / "catalog/parts.json").read_text())
        part_id = catalog["parts"][0]["id"]

        with (
            patch("kicad_tooling.hwrepo.mcp_release_workflow.doctor", return_value=runner_report()),
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.cli_executable", return_value="kicad-cli"
            ),
            patch("kicad_tooling.hwrepo.exports.execute", side_effect=execute),
        ):
            report = workflow.export_project(
                self.root, "arduino-uno-status-led", "local-export", "local"
            )
        self.assertIsInstance(report, ReleaseExportReport)
        self.assertEqual(report.schema_version, "2")
        self.assertIsNotNone(report.project_configuration_identity)
        self.assertEqual(report.project_configuration_identity.project_id, report.project_id)
        self.assertEqual(report.status, "PASS")
        self.assertIn("assembly/purchasing-bom.csv", report.artifacts_sha256)
        report_path = self.root / "build/exports/local-export/files/exports.json"
        self.assertTrue(report_path.is_file())
        report_bytes = report_path.read_bytes()
        project_sources = capture_project_configuration_by_id(self.root, report.project_id)
        project = project_sources.project

        def reference() -> EvidenceFile:
            return EvidenceFile(
                path=report_path.relative_to(self.root).as_posix(),
                sha256=digest(report_path),
            )

        def verify(evidence: EvidenceFile) -> ReleaseExportReport:
            return exports.verify_exports(
                self.root,
                evidence,
                report.source,
                report.project_id,
                project.config,
            )

        self.assertEqual(verify(reference()), report)

        artifact_path = report_path.parent / "assembly/purchasing-bom.csv"
        artifact_bytes = artifact_path.read_bytes()
        artifact_path.write_bytes(artifact_bytes + b"tampered")
        with self.assertRaisesRegex(ValueError, "Missing or changed release export"):
            verify(reference())
        artifact_path.write_bytes(artifact_bytes)

        command_path = report_path.parent / "version.command.json"
        command_bytes = command_path.read_bytes()
        command_payload = json.loads(command_bytes)
        command_payload["returncode"] = 1
        command_path.write_text(json.dumps(command_payload), encoding="utf-8")
        inconsistent = json.loads(report_bytes)
        inconsistent["artifacts_sha256"]["version.command.json"] = digest(command_path)
        report_path.write_text(json.dumps(inconsistent), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "command receipt differs from report: version"):
            verify(reference())
        command_path.write_bytes(command_bytes)
        report_path.write_bytes(report_bytes)

        legacy = json.loads(report_bytes)
        legacy["schema_version"] = "1"
        legacy.pop("project_configuration_identity")
        report_path.write_text(json.dumps(legacy), encoding="utf-8")
        legacy_report = verify(reference())
        self.assertEqual(legacy_report.schema_version, "1")
        self.assertIsNone(legacy_report.project_configuration_identity)
        report_path.write_bytes(report_bytes)

        manifest_path = self.root / project_sources.entry.source.path
        manifest_bytes = manifest_path.read_bytes()
        real_digest = digest
        changed_configuration: list[bool] = []

        def change_manifest_after_artifact_read(path: Path) -> str:
            artifact_digest = real_digest(path)
            if path.resolve() != report_path.resolve() and not changed_configuration:
                manifest_path.write_bytes(manifest_bytes + b"\n")
                changed_configuration.append(True)
            return artifact_digest

        try:
            with (
                patch(
                    "kicad_tooling.hwrepo.exports.digest",
                    side_effect=change_manifest_after_artifact_read,
                ),
                self.assertRaisesRegex(ValueError, "source changed during operation"),
            ):
                verify(reference())
        finally:
            manifest_path.write_bytes(manifest_bytes)

        changed_source = SourceState(
            commit="f" * 40,
            clean=True,
            files_sha256=report.source.files_sha256,
        )
        changed_capture = SourceStateCaptureResult(
            status=SourceStateCaptureStatus.CAPTURED,
            source=changed_source,
        )
        with (
            patch(
                "kicad_tooling.hwrepo.exports.capture_source_state",
                return_value=changed_capture,
            ),
            self.assertRaisesRegex(ValueError, "source changed during verification"),
        ):
            verify(reference())

        report_data = json.loads(report_bytes)
        report_data["project_configuration_identity"]["project_manifest"]["sha256"] = "f" * 64
        report_path.write_text(json.dumps(report_data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "different project configuration identity"):
            verify(reference())

    def test_export_rejects_source_changed_during_runner_preflight(self) -> None:
        def commit_source_change(root: Path, project_id: str, runner: str) -> str:
            (root / "README.md").write_text("Changed during runner preflight\n")
            subprocess.run(("git", "-C", str(root), "add", "README.md"), check=True)
            subprocess.run(
                (
                    "git",
                    "-C",
                    str(root),
                    "-c",
                    "user.name=Test fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    "commit",
                    "-qm",
                    "Concurrent update",
                ),
                check=True,
            )
            return "kicad-cli"

        with (
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.selected_cli",
                side_effect=commit_source_change,
            ),
            patch("kicad_tooling.hwrepo.exports.execute") as execute,
            self.assertRaisesRegex(ValueError, "source changed during native runner preflight"),
        ):
            workflow.export_project(
                self.root,
                "arduino-uno-status-led",
                "preflight-source-change",
                "local",
            )

        execute.assert_not_called()
        self.assertFalse((self.root / "build/exports/preflight-source-change").exists())

    def test_package_roundtrip_keeps_paths_controlled_and_refuses_overwrites(self) -> None:
        fixture = self.release_fixture()
        package = workflow.package_release(fixture.root, fixture.manifest_name, "review-package")
        self.assertEqual(package.status, "PASS")
        path = "build/packages/review-package.zip"
        self.assertEqual(Path(package.package), fixture.root / path)
        self.assertEqual(workflow.verify_package(fixture.root, path).status, "PASS")
        self.assertEqual(workflow.restore_package(fixture.root, path, "review-copy").status, "PASS")
        self.assertTrue((fixture.root / "build/restores/review-copy/.git").is_dir())
        with self.assertRaisesRegex(ValueError, "already exists"):
            workflow.package_release(fixture.root, fixture.manifest_name, "review-package")
        with self.assertRaisesRegex(ValueError, "already exists"):
            workflow.restore_package(fixture.root, path, "review-copy")
        for identifier in ("../escape", "/tmp/outside", "bad/id"):
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                workflow.package_release(fixture.root, fixture.manifest_name, identifier)
        (fixture.root / "README.md").write_text("Changed source\n")
        self.assertEqual(workflow.check_release(fixture.root, fixture.manifest_name).status, "FAIL")
        with self.assertRaisesRegex(ValueError, "not ready"):
            workflow.package_release(fixture.root, fixture.manifest_name, "stale-package")

    def test_release_export_checks_expected_source_before_native_commands(self) -> None:
        sources = capture_project_configuration_by_id(self.root, "arduino-uno-status-led")
        output = self.root / "build/exports/expected-source-mismatch"
        with (
            patch("kicad_tooling.hwrepo.exports.execute") as execute,
            self.assertRaisesRegex(ValueError, "differs from the expected source commit"),
        ):
            exports.export(
                self.root,
                sources.project.config,
                output,
                "kicad-cli",
                project_configuration_sources=sources,
                expected_source_commit="0" * 40,
            )

        execute.assert_not_called()
        self.assertFalse(output.exists())

    def test_subprocess_failure_preserves_output_without_polluting_protocol(self) -> None:
        output = self.root / "build/command-test.json"
        captured = StringIO()
        with (
            redirect_stdout(captured),
            redirect_stderr(captured),
            self.assertRaisesRegex(ValueError, "build/command-test.json"),
        ):
            workflow.captured_command(
                self.root,
                (
                    sys.executable,
                    "-c",
                    "import sys; print('child stdout'); print('child stderr', file=sys.stderr); sys.exit(7)",
                ),
                output,
                30,
            )
        self.assertEqual(captured.getvalue(), "")
        receipt = read_model(output, CommandEvidence)
        self.assertEqual(receipt.returncode, 7)
        self.assertIn("child stdout", receipt.stdout)
        self.assertIn("child stderr", receipt.stderr)
        with patch("kicad_tooling.hwrepo.mcp_release_workflow.run_command") as run:
            with self.assertRaisesRegex(ValueError, "already exists"):
                workflow.captured_command(self.root, (sys.executable, "--version"), output, 30)
            run.assert_not_called()
