"""Selected one-command verification retains useful evidence across runner failures."""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CheckAllSummary,
    CheckEvidence,
    CommandEvidence,
    ValidationSummary,
)
from kicad_tooling.hwrepo.native_container_context import NATIVE_CONTAINER_IMAGE_ENV
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from kicad_tooling.hwrepo.review_overview import build_review_overview
from kicad_tooling.hwrepo.verification_receipts import read_verification_output_manifest
from kicad_tooling.verify import run_command, verify
from tests.native_environment_support import native_runtime_environment_receipt
from tests.verify_support import VerifyFixture, native_summary, write_passing_validation_summary

pytestmark = pytest.mark.template_checkout


class VerifyContainerTests(VerifyFixture):
    def test_container_runner_uses_only_catalogued_image_and_captures_commands(self) -> None:
        commands: list[tuple[str, ...]] = []

        def execute(root: Path, argv: tuple[str, ...], timeout: int) -> CommandEvidence:
            commands.append(argv)
            if "kicad_tooling.native_deps" in argv:
                dependency_output = root / argv[argv.index("--output") + 1]
                dependency_output.mkdir(parents=True)
                write_model(
                    dependency_output / "runtime-environment.json",
                    native_runtime_environment_receipt(argv[argv.index("--image") + 1]),
                )
            elif argv[0] == "docker":
                output = root / argv[argv.index("--output") + 1]
                output.mkdir(parents=True)
                write_model(output / "summary.json", native_summary())
                configuration_sources = capture_project_configuration_by_id(
                    root,
                    "controller",
                )
                write_passing_validation_summary(root, output, configuration_sources)
            return CommandEvidence(
                argv=argv,
                started_utc=datetime.now(UTC).isoformat(),
                returncode=0,
            )

        with (
            self.runner_environment("9.0.0", docker=True),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.run_command", side_effect=execute
            ),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.require_current_native_runtime_environment"
            ) as runtime_check,
            patch(
                "kicad_tooling.hwrepo.design_lint_project_inspection.inspect_design_lint_request",
                return_value=DesignLintReport.model_construct(
                    status="PASS",
                    project_id="controller",
                ),
            ),
        ):
            result = verify(self.root, "controller", depth="native", runner="container")
        self.assertEqual(result.status, "PASS", result.error)
        self.assertEqual(runtime_check.call_count, 2)
        self.assertEqual(result.runner, "container")
        self.assertEqual(len(commands), 2)
        self.assertIn("@sha256:", " ".join(commands[0]))
        self.assertIn("@sha256:", " ".join(commands[1]))
        self.assertTrue(
            any(argument.startswith(f"{NATIVE_CONTAINER_IMAGE_ENV}=") for argument in commands[1])
        )
        self.assertEqual(commands[1][commands[1].index("--project") + 1], "controller")
        receipt = Path(result.run_directory)
        self.assertTrue((receipt / "dependency-command.json").is_file())
        self.assertTrue((receipt / "runtime-environment.json").is_file())
        self.assertTrue((receipt / "native-command.json").is_file())
        manifest = read_verification_output_manifest(
            receipt,
            digest(receipt / "verification.json"),
        )
        self.assertIsNotNone(manifest)
        assert manifest is not None
        self.assertEqual(
            next(
                entry.stage
                for entry in manifest.artifact_entries
                if entry.path == "runtime-environment.json"
            ),
            "native-runtime",
        )
        overview = build_review_overview(
            self.root,
            "controller",
            verification_report=receipt / "verification.json",
            output=Path("build/review-overview/container-runtime"),
        )
        verification_item = next(item for item in overview.items if item.kind == "verification")
        self.assertTrue(
            any(link.label == "runtime-environment.json" for link in verification_item.links)
        )

    def test_container_runtime_mutation_prevents_a_passing_verification(self) -> None:
        def execute(root: Path, argv: tuple[str, ...], timeout: int) -> CommandEvidence:
            if "kicad_tooling.native_deps" in argv:
                dependency_output = root / argv[argv.index("--output") + 1]
                dependency_output.mkdir(parents=True)
                write_model(
                    dependency_output / "runtime-environment.json",
                    native_runtime_environment_receipt(argv[argv.index("--image") + 1]),
                )
            return CommandEvidence(
                argv=argv,
                started_utc=datetime.now(UTC).isoformat(),
                returncode=0,
            )

        with (
            self.runner_environment("9.0.0", docker=True),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.run_command", side_effect=execute
            ),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.require_current_native_runtime_environment",
                side_effect=[
                    None,
                    ValueError(
                        "Prepared native runtime environment changed after its receipt was captured"
                    ),
                ],
            ) as runtime_check,
        ):
            result = verify(self.root, "controller", depth="native", runner="container")

        self.assertEqual(runtime_check.call_count, 2)
        self.assertEqual(result.status, "ERROR")
        self.assertIn("runtime environment changed", result.error or "")
        self.assertTrue((Path(result.run_directory) / "native-command.json").is_file())

    def test_container_success_without_summary_is_a_runner_failure(self) -> None:
        success = CommandEvidence(
            argv=("docker", "run"),
            started_utc=datetime.now(UTC).isoformat(),
            returncode=0,
        )

        def execute(root: Path, argv: tuple[str, ...], timeout: int) -> CommandEvidence:
            if "kicad_tooling.native_deps" in argv:
                dependency_output = root / argv[argv.index("--output") + 1]
                dependency_output.mkdir(parents=True)
                write_model(
                    dependency_output / "runtime-environment.json",
                    native_runtime_environment_receipt(argv[argv.index("--image") + 1]),
                )
            return success

        with (
            self.runner_environment("9.0.0", docker=True),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.run_command", side_effect=execute
            ),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.require_current_native_runtime_environment"
            ),
        ):
            result = verify(self.root, "controller", depth="native", runner="container")
        self.assertEqual(result.status, "FAIL")
        self.assertIn("without native/summary.json", result.next_actions[0])

    def test_custom_output_cannot_escape_ignored_build(self) -> None:
        with self.assertRaisesRegex(ValueError, "ignored build"):
            verify(self.root, "controller", output=Path("projects/controller/review"))

    def test_dependency_failure_stops_native_and_retains_setup_stderr(self) -> None:
        failed = CommandEvidence(
            argv=("python", "-m", "kicad_tooling.native_deps"),
            started_utc=datetime.now(UTC).isoformat(),
            returncode=1,
            stderr="docker: image manifest unavailable",
        )
        with (
            self.runner_environment("9.0.0", docker=True),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.run_command", return_value=failed
            ) as command,
        ):
            result = verify(self.root, "controller", depth="native", runner="container")
        self.assertEqual(result.status, "FAIL")
        self.assertIsNone(result.native)
        self.assertEqual(command.call_count, 1)
        self.assertIn(
            "image manifest unavailable",
            (Path(result.run_directory) / "dependency-command.json").read_text(),
        )
        self.assertIn("dependency-command.json", result.next_actions[0])

    def test_native_failure_keeps_report_and_specific_repair_findings(self) -> None:
        def failing_native(
            root: Path,
            request: NativeProjectCheckRequest,
            *,
            project_configuration_sources: ProjectConfigurationSources,
        ) -> CheckAllSummary:
            output = request.output
            project_output = output / "controller"
            project_output.mkdir(parents=True)
            write_model(
                project_output / "summary.json",
                ValidationSummary(
                    timestamp_utc=datetime.now(UTC).isoformat(),
                    checked_commit="LOCAL_UNBOUND",
                    project_id="controller",
                    checks={
                        "erc": CheckEvidence(
                            status="FAIL",
                            error="2 rule violations",
                        )
                    },
                    status="FAIL",
                    artifacts_sha256={},
                ),
            )
            write_model(output / "summary.json", native_summary("FAIL"))
            return native_summary("FAIL")

        with (
            self.runner_environment("10.0.0"),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.run_native_project_check",
                side_effect=failing_native,
            ),
        ):
            result = verify(self.root, "controller", depth="native", runner="local")
        self.assertEqual(result.status, "FAIL", result.error)
        self.assertIsNotNone(result.diagnosis)
        assert result.diagnosis is not None
        self.assertIn("NATIVE_ERC", {item.code for item in result.diagnosis.findings})
        self.assertTrue((Path(result.run_directory) / "diagnosis.json").is_file())

    def test_timeout_preserves_partial_runner_output(self) -> None:
        expired = subprocess.TimeoutExpired(
            ("docker", "run"),
            30,
            output=b"starting image",
            stderr=b"probe hung",
        )
        with patch(
            "kicad_tooling.hwrepo.project_verification_native.subprocess.run", side_effect=expired
        ):
            result = run_command(self.root, ("docker", "run"), 30)
        self.assertEqual(result.returncode, 124)
        self.assertEqual(result.stdout, "starting image")
        self.assertEqual(result.stderr, "probe hung")

    def test_unavailable_runner_is_an_actionable_failure_before_native_work(self) -> None:
        with (
            self.runner_environment("10.0.6"),
            patch(
                "kicad_tooling.hwrepo.project_verification_native.run_native_project_check"
            ) as native,
        ):
            result = verify(self.root, "controller", depth="native", runner="auto")
        self.assertEqual(result.status, "FAIL")
        self.assertEqual(result.runner, "none")
        self.assertEqual(result.portable.status if result.portable is not None else None, "PASS")
        self.assertIn("Start Docker", result.next_actions[0])
        self.assertIn("--project controller", result.next_actions[0])
        native.assert_not_called()
