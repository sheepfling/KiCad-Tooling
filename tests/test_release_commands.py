"""Release-readiness tests; all release checks remain read-only and non-authorizing."""

from __future__ import annotations

import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    PolicyIssue,
    ProductIndex,
    ProductIndexEntry,
    ProjectManifest,
    ReleaseExportReport,
    ReleasePackageReport,
    ReleaseReadinessReport,
)
from kicad_tooling.hwrepo.project_configuration_sources import capture_project_configuration_by_id
from kicad_tooling.hwrepo.release_export_contract import (
    required_release_export_artifacts,
    required_release_export_command_names,
    required_release_export_command_receipts,
)
from kicad_tooling.hwrepo.release_operation_models import ReleasePreparationRequest
from kicad_tooling.hwrepo.source_state_models import SourceState
from kicad_tooling.release import main as release_main
from tests.release_test_support import ReleaseReadinessFixture


class ReleaseCommandTests(ReleaseReadinessFixture):
    def test_export_and_package_operations_accept_text_format(self) -> None:
        project = read_model(
            self.root / "examples/projects/arduino-uno-status-led/project.json", ProjectManifest
        )
        self.assertIsNotNone(project.release_exports)
        assert project.release_exports is not None
        settings = project.release_exports
        command = CommandEvidence(
            argv=("kicad-cli", "export"),
            started_utc="2026-01-01T00:00:00Z",
            returncode=0,
        )
        commands = {name: command for name in required_release_export_command_names(settings)}
        artifacts = {name: "a" * 64 for name in required_release_export_artifacts(settings)}
        artifacts.update(
            {
                **{name: "d" * 64 for name in required_release_export_command_receipts(commands)},
                "fabrication/board.gbr": "b" * 64,
                "fabrication/board.drl": "c" * 64,
            }
        )
        project_configuration_sources = capture_project_configuration_by_id(self.root, project.id)
        export_report = ReleaseExportReport(
            project_id=project.id,
            source=SourceState(commit=self.commit, clean=True),
            project_configuration_identity=project_configuration_sources.identity,
            toolchain_id=project.toolchain_id,
            settings=settings,
            commands=commands,
            artifacts_sha256=artifacts,
            status="PASS",
        )
        self.assertEqual(export_report.schema_version, "2")
        output = self.root / "build/export-cli-test"
        with patch(
            "kicad_tooling.hwrepo.exports.export", return_value=export_report
        ) as export_service:
            captured = StringIO()
            argv = [
                "kicad_tooling.release",
                "export",
                "--root",
                str(self.root),
                "--project",
                project.id,
                "--output",
                str(output),
                "--expected-source-commit",
                self.commit,
                "--format",
                "text",
            ]
            with patch.object(sys, "argv", argv), redirect_stdout(captured):
                self.assertEqual(release_main(), 0)
            self.assertIn(f"PASS: release export for {project.id}", captured.getvalue())
            self.assertIn(f"Output: {output}", captured.getvalue())
            self.assertEqual(export_service.call_args.kwargs["expected_source_commit"], self.commit)

        package_report = ReleasePackageReport(
            status="PASS",
            source_commit=self.commit,
            package="/tmp/release.zip",
            package_sha256="b" * 64,
            manifest="build/releases/test/manifest.json",
        )
        for command, arguments in (
            ("package", ["--manifest", package_report.manifest, "--output", "/tmp/release.zip"]),
            ("verify", ["--archive", package_report.package]),
            ("restore", ["--archive", package_report.package, "--destination", "/tmp/restored"]),
        ):
            with (
                self.subTest(command=command),
                patch(f"kicad_tooling.hwrepo.packaging.{command}", return_value=package_report),
            ):
                captured = StringIO()
                argv = [
                    "kicad_tooling.release",
                    command,
                    "--root",
                    str(self.root),
                    *arguments,
                    "--format",
                    "text",
                ]
                with patch.object(sys, "argv", argv), redirect_stdout(captured):
                    self.assertEqual(release_main(), 0)
                self.assertIn(f"PASS: release {command}", captured.getvalue())
                self.assertIn("SHA-256: " + package_report.package_sha256, captured.getvalue())
                if command == "restore":
                    self.assertIn(f"Restored to: {Path('/tmp/restored')}", captured.getvalue())

    def test_prepare_json_is_one_document_and_default_output_remains_human(self) -> None:
        manifest = self.manifest()
        argv = [
            "kicad_tooling.release",
            "prepare",
            "--root",
            str(self.root),
            "--release-id",
            manifest.release_id,
            "--project",
            "passive-signal-reference",
            "--expected-source-commit",
            manifest.source_commit,
        ]
        with patch(
            "kicad_tooling.hwrepo.releasing.prepare_request", return_value=manifest
        ) as prepared:
            machine_output = StringIO()
            with patch.object(sys, "argv", [*argv, "--json"]), redirect_stdout(machine_output):
                self.assertEqual(release_main(), 0)
            request = prepared.call_args.args[1]
            self.assertIsInstance(request, ReleasePreparationRequest)
            self.assertEqual(request.release_id, manifest.release_id)
            self.assertEqual(request.project_ids, ("passive-signal-reference",))
            self.assertEqual(request.expected_source_commit, manifest.source_commit)
            self.assertEqual(
                json.loads(machine_output.getvalue()), manifest.model_dump(mode="json")
            )

            alias_output = StringIO()
            with (
                patch.object(sys, "argv", [*argv, "--format", "json"]),
                redirect_stdout(alias_output),
            ):
                self.assertEqual(release_main(), 0)
            self.assertEqual(alias_output.getvalue(), machine_output.getvalue())

            human_output = StringIO()
            with patch.object(sys, "argv", argv), redirect_stdout(human_output):
                self.assertEqual(release_main(), 0)
        self.assertEqual(
            human_output.getvalue(),
            f"Prepared engineering_review candidate {manifest.release_id}\n"
            f"Source: {manifest.source_commit}; toolchain: {manifest.toolchain_id}\n"
            f"Retained {len(manifest.artifacts)} artifacts. Review is required before manufacture.\n"
            f"Candidate written to build/releases/{manifest.release_id}/manifest.json\n",
        )

        with (
            patch.object(sys, "argv", [*argv, "--json", "--format", "text"]),
            redirect_stderr(StringIO()),
            self.assertRaises(SystemExit) as error,
        ):
            release_main()
        self.assertEqual(error.exception.code, 2)

    def test_prepare_variant_lookup_skips_unrelated_product_and_names_bad_selection(self) -> None:
        index_path = self.root / "catalog/products.json"
        index = read_model(index_path, ProductIndex)
        broken_path = self.root / "examples/products/broken-legacy/product.json"
        broken_path.parent.mkdir(parents=True)
        broken_path.write_bytes(b"{bad JSON")
        write_model(
            index_path,
            index.model_copy(
                update={
                    "products": (
                        *index.products,
                        ProductIndexEntry(
                            id="broken-legacy",
                            path="examples/products/broken-legacy/product.json",
                            project_ids=(),
                        ),
                    )
                }
            ),
        )
        argv = [
            "kicad_tooling.release",
            "prepare",
            "--root",
            str(self.root),
            "--release-id",
            "scoped-variant",
            "--variant",
            "status-indicator-system:STANDARD",
        ]
        with (
            patch(
                "kicad_tooling.hwrepo.releasing.prepare_request", return_value=self.manifest()
            ) as prepared,
            patch.object(sys, "argv", argv),
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(release_main(), 0)
        request = prepared.call_args.args[1]
        self.assertIsInstance(request, ReleasePreparationRequest)
        self.assertEqual(request.variants[0].product, "status-indicator-system")

        for selection, expected in (
            ("unknown:STANDARD", "Unknown release product"),
            ("status-indicator-system:missing", "Unknown variant"),
        ):
            with self.subTest(selection=selection):
                error_text = StringIO()
                with (
                    patch.object(sys, "argv", [*argv[:-1], selection]),
                    redirect_stderr(error_text),
                    self.assertRaises(SystemExit) as error,
                ):
                    release_main()
                self.assertEqual(error.exception.code, 2)
                self.assertIn(expected, error_text.getvalue())

    def test_release_check_text_shows_issues_and_default_remains_json(self) -> None:
        manifest = self.manifest()
        manifest_name = "release-cli-test.json"
        write_model(self.root / manifest_name, manifest)
        issue = PolicyIssue(
            code="RELEASE_EVIDENCE",
            location="evidence.native",
            message="Native evidence is missing",
        )
        report = ReleaseReadinessReport(
            release_id=manifest.release_id,
            release_class=manifest.release_class,
            source=SourceState(commit=self.commit, clean=True),
            status="FAIL",
            issues=(issue,),
        )
        argv = [
            "kicad_tooling.release",
            "check",
            "--root",
            str(self.root),
            "--manifest",
            manifest_name,
        ]
        with patch("kicad_tooling.release.check", return_value=report):
            human_output = StringIO()
            with (
                patch.object(sys, "argv", [*argv, "--format", "text"]),
                redirect_stdout(human_output),
            ):
                self.assertEqual(release_main(), 1)
            self.assertIn("FAIL: release readiness", human_output.getvalue())
            self.assertIn(
                "RELEASE_EVIDENCE at evidence.native: Native evidence is missing",
                human_output.getvalue(),
            )

            machine_output = StringIO()
            with patch.object(sys, "argv", argv), redirect_stdout(machine_output):
                self.assertEqual(release_main(), 1)
            self.assertEqual(json.loads(machine_output.getvalue()), report.model_dump(mode="json"))
