"""Selected one-command verification retains useful evidence across runner failures."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import MutableMapping
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from typing import cast
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from kicad_tooling.check_toolchain import cli_executable
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.models import (
    CheckAllSummary,
)
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.project_configuration_sources import (
    ProjectConfigurationSelection,
    ProjectConfigurationSources,
)
from kicad_tooling.hwrepo.project_static_pipeline import (
    ProjectStaticPipelineCapture,
    run_project_static_pipeline_capture,
)
from kicad_tooling.hwrepo.project_static_pipeline_models import (
    ProjectStaticPipelineReport,
    ProjectStaticPipelineRequest,
)
from kicad_tooling.hwrepo.project_verification import verify_request
from kicad_tooling.hwrepo.project_verification_models import ProjectVerificationRequest
from kicad_tooling.hwrepo.review_overview import build_review_overview
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory
from kicad_tooling.hwrepo.verification_receipts import read_verification_output_manifest
from kicad_tooling.verify import container_command, format_report, verify
from tests.verify_support import VerifyFixture, native_summary, write_passing_validation_summary

pytestmark = pytest.mark.template_checkout


class VerifyTests(VerifyFixture):
    def test_typed_operation_and_compatibility_adapter_produce_equivalent_results(self) -> None:
        typed = verify_request(self.root, ProjectVerificationRequest(project_id="controller"))
        compatible = verify(self.root, "controller")

        self.assertEqual(typed.status, compatible.status)
        self.assertEqual(typed.depth, compatible.depth)
        self.assertEqual(typed.portable, compatible.portable)
        self.assertNotEqual(typed.run_directory, compatible.run_directory)

    def test_portable_attempts_use_distinct_ignored_receipts_and_typed_json(self) -> None:
        first = verify(self.root, "controller")
        second = verify(self.root, "controller")
        self.assertEqual(first.status, "PASS")
        self.assertEqual(first.portable.status if first.portable is not None else None, "PASS")
        self.assertNotEqual(first.run_directory, second.run_directory)
        receipt = Path(first.run_directory)
        self.assertTrue(receipt.is_relative_to(self.root / "build"))
        self.assertEqual(json.loads((receipt / "verification.json").read_text())["status"], "PASS")
        self.assertIn("portable", (receipt / "events.log").read_text())
        self.assertEqual(json.loads((receipt / "run.json").read_text())["status"], "PASS")
        manifest = read_verification_output_manifest(receipt, digest(receipt / "verification.json"))
        self.assertIsNotNone(manifest)
        assert manifest is not None
        self.assertTrue(manifest.source_stable)
        self.assertIsNotNone(manifest.artifact_digest("portable.json"))
        self.assertIn("examples/projects/controller/project.json", manifest.source_hashes)
        self.assertIsInstance(manifest.source_hashes, MappingProxyType)
        self.assertIsInstance(manifest.artifact_entries, tuple)
        with self.assertRaises(TypeError):
            cast(MutableMapping[RepositoryPath, Digest], manifest.source_hashes)[
                "examples/projects/controller/project.json"
            ] = "0" * 64
        with self.assertRaises(ValidationError):
            manifest.artifact_entries[0].path = "changed.json"  # type: ignore[misc]
        self.assertIn("Electrical analysis: NOT_RUN", format_report(first))
        self.assertIn("--init", " ".join(first.next_actions))

    def test_overview_detects_changed_verification_output_and_source(self) -> None:
        result = verify(self.root, "controller")
        selected = Path(result.run_directory) / "verification.json"

        def item(name: str):
            overview = build_review_overview(
                self.root,
                "controller",
                verification_report=selected,
                output=Path("build/review-overview") / name,
            )
            return next(entry for entry in overview.items if entry.kind == "verification")

        current = item("verification-current")
        self.assertEqual(current.freshness, "CURRENT")
        self.assertTrue(any(link.label == "portable.json" for link in current.links))
        self.assertIn(
            "Checkout inputs",
            (self.root / "build/review-overview/verification-current/index.html").read_text(),
        )
        saved_text = selected.parent / "verification.txt"
        original = saved_text.read_text(encoding="utf-8")
        saved_text.write_text(original + "changed\n", encoding="utf-8")
        changed_output = item("verification-output-changed")
        self.assertEqual(changed_output.freshness, "STALE")
        self.assertFalse(any(link.label == "verification.txt" for link in changed_output.links))
        saved_text.write_text(original, encoding="utf-8")
        manifest_path = selected.parent / "verification-artifacts.json"
        original_manifest = manifest_path.read_text(encoding="utf-8")
        manifest = read_verification_output_manifest(selected.parent, digest(selected))
        assert manifest is not None
        write_model(
            manifest_path,
            manifest.model_copy(update={"report_sha256": "0" * 64}),
        )
        invalid = item("verification-manifest-changed")
        self.assertEqual(invalid.freshness, "STALE")
        self.assertFalse(any(link.label == "portable.json" for link in invalid.links))
        manifest_path.write_text(original_manifest, encoding="utf-8")
        source = self.root / "examples/projects/controller/project.json"
        original_source = source.read_text(encoding="utf-8")
        source.write_text(original_source + "\n", encoding="utf-8")
        self.assertEqual(item("verification-source-changed").freshness, "STALE")
        source.write_text(original_source, encoding="utf-8")
        (self.root / "docs/untracked-review.md").write_text("new project input\n", encoding="utf-8")
        self.assertEqual(item("verification-input-added").freshness, "STALE")

    def test_source_changed_during_verification_marks_receipt_unstable(self) -> None:
        source = self.root / "examples/projects/controller/project.json"
        original_source = source.read_text(encoding="utf-8")

        def change_source(root: Path, *args: object, **kwargs: object) -> object:
            source.write_text(original_source + "\n", encoding="utf-8")
            return run_project_static_pipeline_capture(root, *args, **kwargs)

        try:
            with patch(
                "kicad_tooling.hwrepo.project_verification.run_project_static_pipeline_capture",
                side_effect=change_source,
            ):
                result = verify(self.root, "controller")
        finally:
            source.write_text(original_source, encoding="utf-8")
        receipt = Path(result.run_directory)
        manifest = read_verification_output_manifest(receipt, digest(receipt / "verification.json"))
        assert manifest is not None
        self.assertFalse(manifest.source_stable)
        overview = build_review_overview(
            self.root,
            "controller",
            verification_report=receipt / "verification.json",
            output=Path("build/review-overview/unstable-verification"),
        )
        item = next(entry for entry in overview.items if entry.kind == "verification")
        self.assertEqual(item.freshness, "STALE")

    def test_cli_json_stdout_stays_parseable_while_progress_goes_to_stderr(self) -> None:
        command = subprocess.run(
            (
                sys.executable,
                "-I",
                "-B",
                "-m",
                "kicad_tooling.verify",
                "--root",
                str(self.root),
                "--project",
                "controller",
                "--format",
                "json",
            ),
            cwd=self.root,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(command.returncode, 0, command.stderr)
        result = json.loads(command.stdout)
        self.assertEqual(result["status"], "PASS")
        self.assertIn("verify: project-selection", command.stderr)

    def test_unknown_project_produces_discovery_coaching_not_a_tool_crash(self) -> None:
        result = verify(self.root, "not-a-board")
        self.assertEqual(result.status, "FAIL")
        self.assertIsNotNone(result.diagnosis)
        assert result.diagnosis is not None
        self.assertEqual(result.diagnosis.findings[0].code, "DISCOVERY")
        self.assertTrue((Path(result.run_directory) / "diagnosis.txt").is_file())

    def test_failed_portable_diagnosis_reuses_the_source_bound_capture(self) -> None:
        failed_reports: list[ProjectStaticPipelineReport] = []

        def fail_capture(
            root: Path,
            request: ProjectStaticPipelineRequest,
            *,
            project_configuration_selection: ProjectConfigurationSelection,
            source_hashes_before: SourceHashInventory | None = None,
        ) -> ProjectStaticPipelineCapture:
            capture = run_project_static_pipeline_capture(
                root,
                request,
                project_configuration_selection=project_configuration_selection,
                source_hashes_before=source_hashes_before,
            )
            baseline = capture.report
            failed = baseline.model_copy(
                update={
                    "status": "FAIL",
                    "registry": baseline.registry.model_copy(
                        update={
                            "status": "FAIL",
                            "issues": ("Deliberate captured registry finding",),
                        }
                    ),
                }
            )
            failed_reports.append(failed)
            return replace(capture, report=failed)

        with (
            patch(
                "kicad_tooling.hwrepo.project_verification.run_project_static_pipeline_capture",
                side_effect=fail_capture,
            ) as first_run,
            patch(
                "kicad_tooling.hwrepo.diagnostics.run_project_static_pipeline_capture",
                side_effect=AssertionError("portable rerun"),
            ) as rerun,
        ):
            result = verify(self.root, "controller")
        self.assertEqual(result.status, "FAIL", result.error)
        first_run.assert_called_once()
        self.assertEqual(
            first_run.call_args.args[1],
            ProjectStaticPipelineRequest(project_ids=("controller",)),
        )
        captured_selection = first_run.call_args.kwargs["project_configuration_selection"]
        self.assertEqual(captured_selection.project_ids, ("controller",))
        rerun.assert_not_called()
        self.assertEqual(
            json.loads((Path(result.run_directory) / "portable.json").read_text()),
            failed_reports[0].model_dump(mode="json"),
        )
        self.assertIsNotNone(result.diagnosis)
        assert result.diagnosis is not None
        self.assertIn(
            "Deliberate captured registry finding",
            {item.observed for item in result.diagnosis.findings},
        )

    def test_local_runner_uses_the_selected_project_and_exact_version(self) -> None:
        def native(
            root: Path,
            request: NativeProjectCheckRequest,
            *,
            project_configuration_sources: ProjectConfigurationSources,
        ) -> CheckAllSummary:
            write_passing_validation_summary(
                root,
                request.output,
                project_configuration_sources,
            )
            return native_summary()

        with (
            self.runner_environment("10.0.0"),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.run_native_project_check",
                side_effect=native,
            ) as native_check,
            patch(
                "kicad_tooling.hwrepo.design_lint_project_inspection.inspect_design_lint_request",
                return_value=DesignLintReport.model_construct(
                    status="PASS",
                    project_id="controller",
                ),
            ),
        ):
            result = verify(self.root, "controller", depth="native", runner="local")
        self.assertEqual(result.status, "PASS", result.error)
        self.assertEqual(result.runner, "local")
        args = native_check.call_args.args
        self.assertEqual(args[0], self.root.resolve())
        request = args[1]
        self.assertEqual(request.cli, "kicad-cli")
        self.assertEqual(request.project_ids, ("controller",))
        self.assertTrue(request.output.is_relative_to(self.root / "build"))
        self.assertIsNotNone(native_check.call_args.kwargs["project_configuration_sources"])

    def test_native_stage_rejects_configuration_change_after_capture(self) -> None:
        def change_catalog(
            root: Path,
            request: NativeProjectCheckRequest,
            *,
            project_configuration_sources: ProjectConfigurationSources,
        ) -> CheckAllSummary:
            self.assertEqual(request.project_ids, ("controller",))
            catalog = root / project_configuration_sources.toolchains_catalog_source.path
            catalog.write_bytes(catalog.read_bytes() + b" ")
            return native_summary()

        with (
            self.runner_environment("10.0.0"),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.run_native_project_check",
                side_effect=change_catalog,
            ),
        ):
            result = verify(self.root, "controller", depth="native", runner="local")
        self.assertEqual(result.status, "ERROR")
        self.assertIn("Project verification configuration source changed", result.error or "")

    def test_relative_cli_path_uses_callers_cwd_with_a_different_root(self) -> None:
        caller = self.root.parent / "caller"
        executable = caller / "bin" / "kicad-cli"
        executable.parent.mkdir(parents=True)
        executable.write_text("fixture", encoding="utf-8")
        relative_cli = "./bin/kicad-cli"

        def native(
            root: Path,
            request: NativeProjectCheckRequest,
            *,
            project_configuration_sources: ProjectConfigurationSources,
        ) -> CheckAllSummary:
            self.assertEqual(request.project_ids, ("controller",))
            self.assertEqual(request.cli, relative_cli)
            self.assertEqual(cli_executable(request.cli), str(executable.resolve()))
            write_passing_validation_summary(
                root,
                request.output,
                project_configuration_sources,
            )
            return native_summary()

        original_cwd = Path.cwd()
        try:
            os.chdir(caller)
            with (
                self.runner_environment("10.0.0"),
                patch(
                    "kicad_tooling.hwrepo.project_verification_native.run_native_project_check",
                    side_effect=native,
                ),
                patch(
                    "kicad_tooling.hwrepo.design_lint_project_inspection.inspect_design_lint_request",
                    return_value=DesignLintReport.model_construct(
                        status="PASS",
                        project_id="controller",
                    ),
                ),
            ):
                result = verify(
                    self.root, "controller", depth="native", runner="local", cli=relative_cli
                )
        finally:
            os.chdir(original_cwd)
        self.assertEqual(result.status, "PASS", result.error)

    def test_windows_container_command_does_not_request_posix_user(self) -> None:
        with patch("kicad_tooling.hwrepo.project_verification_native.sys.platform", "win32"):
            command = container_command(
                self.root,
                "kicad@sha256:" + "0" * 64,
                "controller",
                self.root / "build/deps",
                self.root / "build/native",
            )
        self.assertNotIn("--user", command)
