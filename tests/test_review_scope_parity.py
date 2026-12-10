"""CLI/MCP engineering-review selection parity with explicitly synthetic native evidence."""

from __future__ import annotations

import csv
import json
import shutil
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling import release as release_cli
from kicad_tooling.hwrepo import mcp_workflow as workflow
from kicad_tooling.hwrepo import release_scope, releasing
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    CommandEvidence,
    ReleaseClass,
    ReleaseManifest,
    ReleaseStatus,
)
from kicad_tooling.hwrepo.product import load_repository
from kicad_tooling.hwrepo.release_operation_models import (
    ReleasePreparationFailureReceipt,
    ReleasePreparationRequest,
)
from kicad_tooling.hwrepo.release_population import expected_board_population
from tests import test_release_evidence
from tests.support import captured_source_state


class ReviewScopeParityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.fixture = test_release_evidence.ReleaseEvidenceTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def synthetic_native(
        self,
        _root,
        project,
        output,
        _cli,
        _dependencies,
        export_only=False,
        assembly_variant=None,
        **_kwargs,
    ):
        """Selection evidence only; these minimal records cannot establish release readiness."""
        output.mkdir(parents=True)
        filename = "exports.json" if export_only else "summary.json"
        (output / filename).write_text(
            json.dumps({"synthetic_project": project.id}), encoding="utf-8"
        )
        if export_only:
            product = load_repository(self.root).products[0]
            population = expected_board_population(product, "UNO_ONLY", project.id) or {}
            (output / "assembly").mkdir()
            with (output / "assembly/bom.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(("Reference", "Value", "Footprint", "PartID", "DNP"))
                for reference, part_id in sorted(population.items()):
                    writer.writerow((reference, "Synthetic", "Synthetic:Footprint", part_id, ""))

    def cli(self, *arguments: str) -> tuple[int, str]:
        output = StringIO()
        with (
            patch.object(
                sys,
                "argv",
                [
                    "kicad_tooling.release",
                    "prepare",
                    "--root",
                    str(self.root),
                    "--format",
                    "json",
                    *arguments,
                ],
            ),
            redirect_stdout(output),
        ):
            code = release_cli.main()
        return code, output.getvalue()

    @pytest.mark.parity_lint
    async def test_actual_cli_and_mcp_prepare_same_project_variant_scope(self) -> None:
        projects = ("passive-signal-reference", "arduino-uno-status-led")
        variants = ("status-indicator-system:UNO_ONLY",)
        # This test compares selected-scope routing; the generated native/export files are synthetic.
        with (
            patch(
                "kicad_tooling.hwrepo.release_preparation.run_native",
                side_effect=self.synthetic_native,
            ),
            patch("kicad_tooling.hwrepo.release_preparation.verify_native"),
            patch("kicad_tooling.hwrepo.release_preparation.verify_exports"),
            patch("kicad_tooling.hwrepo.release_preparation.capture_release_bom_population"),
            patch("kicad_tooling.hwrepo.release_preparation.verify_board_population_from_source"),
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.selected_cli", return_value="kicad-cli"
            ),
        ):
            status, output = self.cli(
                "--release-id",
                "cli-scope",
                "--project",
                projects[0],
                "--project",
                projects[1],
                "--variant",
                variants[0],
                "--cli",
                "kicad-cli",
            )
            self.assertEqual(status, 0, output)
            cli = ReleaseManifest.model_validate_json(output)
            async with Client(
                create_server(self.root, allow_checks=True, allow_exports=True), mode="legacy"
            ) as client:
                result = await client.call_tool(
                    "prepare_review_scope",
                    {
                        "release_id": "mcp-scope",
                        "project_ids": list(projects),
                        "variants": list(variants),
                        "runner": "local",
                    },
                )
            self.assertFalse(result.is_error, result.content)
            mcp = ReleaseManifest.model_validate_json(json.dumps(result.structured_content))
        self.assertEqual(cli.projects, mcp.projects)
        self.assertEqual(cli.variants, mcp.variants)
        self.assertEqual(cli.toolchain_id, mcp.toolchain_id)
        self.assertEqual(cli.source_commit, mcp.source_commit)
        self.assertEqual(set(cli.evidence.native), set(mcp.evidence.native))
        self.assertEqual(len(mcp.evidence.native), 5)
        self.assertEqual(cli.evidence.exports.keys(), mcp.evidence.exports.keys())
        for manifest in (cli, mcp):
            self.assertEqual(manifest.release_class, ReleaseClass.ENGINEERING_REVIEW)
            self.assertEqual(manifest.status, ReleaseStatus.CANDIDATE)
            self.assertIsNone(manifest.approval)
        product = "products/status-indicator-system/UNO_ONLY.bom.csv"
        self.assertEqual(
            (self.root / "build/releases/cli-scope" / product).read_bytes(),
            (self.root / "build/releases/mcp-scope" / product).read_bytes(),
        )

    def test_invalid_scope_and_mixed_toolchains_fail_before_runner_or_output(self) -> None:
        invalid = (
            ((), ()),
            (("missing-project",), ()),
            (("passive-signal-reference", "passive-signal-reference"), ()),
            (("controller", "passive-signal-reference"), ()),
            ((), ("malformed",)),
            ((), ("missing-product:STANDARD",)),
            ((), ("status-indicator-system:missing",)),
            ((), ("status-indicator-system:STANDARD", "status-indicator-system:STANDARD")),
        )
        for index, (projects, variants) in enumerate(invalid):
            with self.subTest(projects=projects, variants=variants):
                with patch("kicad_tooling.hwrepo.mcp_release_workflow.selected_cli") as runner:
                    with self.assertRaises(ValueError):
                        workflow.prepare_review_scope(
                            self.root, f"invalid-{index}", projects, variants
                        )
                    runner.assert_not_called()
                self.assertFalse((self.root / f"build/releases/invalid-{index}").exists())

    @pytest.mark.parity_lint
    def test_saved_portable_and_valid_native_evidence_support_same_package_lifecycle(self) -> None:
        def copy_native(_root, _project, output, _cli, _dependencies, export_only=False, **_kwargs):
            self.assertFalse(export_only)
            shutil.copytree(self.fixture.native_path.parent, output)

        with (
            patch("kicad_tooling.hwrepo.release_preparation.run_native", side_effect=copy_native),
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.selected_cli", return_value="kicad-cli"
            ),
        ):
            result = workflow.prepare_review_scope(
                self.root,
                "retained-scope",
                (self.fixture.project_id,),
                portable="build/releases/test/portable.json",
                runner="local",
            )
        self.assertEqual(result.evidence.portable.path, "build/releases/test/portable.json")
        self.assertIsNone(result.approval)
        manifest = "build/releases/retained-scope/manifest.json"
        self.assertEqual(workflow.check_release(self.root, manifest).status, "PASS")
        self.assertEqual(
            workflow.package_release(self.root, manifest, "scope-package").status, "PASS"
        )
        self.assertEqual(
            workflow.verify_package(self.root, "build/packages/scope-package.zip").status, "PASS"
        )
        self.assertEqual(
            workflow.restore_package(
                self.root,
                "build/packages/scope-package.zip",
                "scope-restored",
            ).status,
            "PASS",
        )

    def test_saved_portable_paths_and_stale_source_are_rejected_before_runner(self) -> None:
        outside = self.root.parent / "portable.json"
        shutil.copy2(self.root / "build/releases/test/portable.json", outside)
        linked = self.root / "build/linked-portable.json"
        try:
            linked.symlink_to(outside)
        except OSError as exc:
            self.skipTest(str(exc))
        for index, portable in enumerate(
            (
                "../portable.json",
                str(outside),
                "catalog/projects.json",
                "build/linked-portable.json",
            )
        ):
            with self.subTest(portable=portable):
                with patch("kicad_tooling.hwrepo.mcp_release_workflow.selected_cli") as runner:
                    with self.assertRaises(ValueError):
                        workflow.prepare_review_scope(
                            self.root,
                            f"bad-portable-{index}",
                            (self.fixture.project_id,),
                            portable=portable,
                        )
                    runner.assert_not_called()
                self.assertFalse((self.root / f"build/releases/bad-portable-{index}").exists())
        portable = self.root / "build/releases/test/portable.json"
        data = json.loads(portable.read_text())
        data["source"]["commit"] = "a" * 40
        portable.write_text(json.dumps(data), encoding="utf-8")
        with patch("kicad_tooling.hwrepo.mcp_release_workflow.selected_cli") as runner:
            with self.assertRaises(ValueError):
                workflow.prepare_review_scope(
                    self.root,
                    "stale-portable",
                    (self.fixture.project_id,),
                    portable=portable.relative_to(self.root).as_posix(),
                )
            runner.assert_not_called()
        self.assertFalse((self.root / "build/releases/stale-portable").exists())

    def test_container_scope_preserves_capture_binding_and_command_receipt(self) -> None:
        project = self.fixture.project_id
        variant = "status-indicator-system:STANDARD"
        from kicad_tooling.hwrepo.release_variants import resolve_variants

        selection = resolve_variants(self.root, (variant,))
        expected = self.fixture.manifest.model_copy(
            update={
                "release_id": "container-scope",
                "projects": (project,),
                "variants": selection,
            }
        )

        def command(root, argv, timeout):
            self.assertEqual(timeout, 1800)
            self.assertIn("--variant", argv)
            self.assertIn(variant, argv)
            self.assertIn("--project", argv)
            self.assertIn(project, argv)
            self.assertIn("--expected-source-commit", argv)
            self.assertIn(captured_source_state(self.root).commit, argv)
            self.assertNotIn("--cli", argv)
            output = root / "build/releases/container-scope"
            output.mkdir(parents=True)
            write_model(output / "manifest.json", expected)
            return CommandEvidence(
                argv=argv,
                started_utc="2026-01-01T00:00:00Z",
                returncode=0,
                stdout="Dependency progress, not protocol JSON\n",
            )

        stdout = StringIO()
        with (
            patch("kicad_tooling.hwrepo.mcp_release_workflow.selected_cli", return_value=None),
            patch.object(
                release_scope,
                "load_release_repository_capture",
                wraps=release_scope.load_release_repository_capture,
            ) as capture_repository,
            patch("kicad_tooling.hwrepo.mcp_release_workflow.run_command", side_effect=command),
            redirect_stdout(stdout),
        ):
            report = workflow.prepare_review_scope(
                self.root,
                "container-scope",
                (project,),
                (variant,),
                runner="container",
            )
        self.assertEqual(report, expected)
        self.assertEqual(stdout.getvalue(), "")
        capture_repository.assert_called_once()
        receipt = read_model(
            self.root / "build/releases/container-scope.command.json", CommandEvidence
        )
        self.assertIn("not protocol JSON", receipt.stdout)

    def test_container_failure_receipt_records_cli_request_and_resolved_scope(self) -> None:
        project = self.fixture.project_id
        variant = "status-indicator-system:STANDARD"
        from kicad_tooling.hwrepo.release_variants import resolve_variants

        selections = resolve_variants(self.root, (variant,))
        captured_source = captured_source_state(self.root)
        started_utc = "2026-01-01T00:00:00Z"

        def fail_portable_pipeline(*_args, **_kwargs):
            raise ValueError("Synthetic container portable failure")

        def execute_cli(_root, argv, timeout):
            self.assertEqual(timeout, 1800)
            self.assertIn("--expected-source-commit", argv)
            self.assertIn(captured_source.commit, argv)
            stderr = StringIO()
            with patch.object(sys, "argv", [argv[4], *argv[5:]]), redirect_stderr(stderr):
                try:
                    returncode = release_cli.main()
                except SystemExit as exc:
                    returncode = exc.code if isinstance(exc.code, int) else 2
            return CommandEvidence(
                argv=argv,
                started_utc=started_utc,
                returncode=returncode,
                stderr=stderr.getvalue(),
            )

        with (
            patch("kicad_tooling.hwrepo.mcp_release_workflow.selected_cli", return_value=None),
            patch(
                "kicad_tooling.hwrepo.release_preparation.run_project_static_pipeline",
                side_effect=fail_portable_pipeline,
            ),
            patch("kicad_tooling.hwrepo.mcp_release_workflow.run_command", side_effect=execute_cli),
            self.assertRaisesRegex(ValueError, "Workflow command failed"),
        ):
            workflow.prepare_review_scope(
                self.root,
                "container-failed",
                (project,),
                (variant,),
                runner="container",
            )

        output = self.root / "build/releases/container-failed"
        receipt = read_model(output / "preparation-failure.json", ReleasePreparationFailureReceipt)
        request = receipt.request
        selected_project_ids = receipt.selected_project_ids
        assert request is not None
        assert selected_project_ids is not None
        self.assertEqual(receipt.source, captured_source)
        self.assertEqual(request.release_id, "container-failed")
        self.assertEqual(request.project_ids, (project,))
        self.assertEqual(request.variants[0].product, "status-indicator-system")
        self.assertEqual(request.expected_source_commit, captured_source.commit)
        candidate = self.fixture.manifest.model_copy(
            update={
                "release_id": "container-failed",
                "projects": (project,),
                "variants": selections,
            }
        )
        expected_scope = releasing.capture_selected_scope(self.root, candidate, captured_source)
        self.assertEqual(
            selected_project_ids,
            tuple(selected.id for selected in expected_scope.projects),
        )
        command = read_model(
            self.root / "build/releases/container-failed.command.json", CommandEvidence
        )
        self.assertEqual(command.returncode, 2)
        self.assertIn("container-failed/preparation-failure.json", command.stderr)

    def test_expected_source_commit_mismatch_stops_before_preparation_output(self) -> None:
        request = ReleasePreparationRequest(
            release_id="mismatched-preflight-source",
            project_ids=(self.fixture.project_id,),
            cli="kicad-cli",
            expected_source_commit="f" * 40,
        )
        with self.assertRaisesRegex(ValueError, "differs from the native-runner preflight capture"):
            releasing.prepare_request(self.root, request)
        self.assertFalse((self.root / "build/releases/mismatched-preflight-source").exists())

    def test_project_source_change_during_runner_preflight_blocks_the_captured_scope(self) -> None:
        product_id = "status-indicator-system"
        product_source = load_repository(self.root).product_sources[product_id]
        product_path = self.root / product_source.path
        original = product_path.read_bytes()
        captured_source = captured_source_state(self.root)

        def advance_source_during_doctor(_root, _project_id, _runner):
            product_path.write_bytes(original + b"\n")
            self.fixture.git("add", "--", product_source.path)
            self.fixture.git(
                "-c",
                "user.name=Test fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "commit",
                "-qm",
                "Source changed during native runner preflight",
            )
            return "kicad-cli"

        with (
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.selected_cli",
                side_effect=advance_source_during_doctor,
            ),
            patch.object(releasing, "prepare_request", wraps=releasing.prepare_request) as prepare,
            self.assertRaisesRegex(
                ValueError, "Source changed after the release scope was captured"
            ),
        ):
            workflow.prepare_review_scope(
                self.root,
                "stale-runner-scope",
                variants=("status-indicator-system:UNO_ONLY",),
                runner="local",
            )

        prepare.assert_not_called()
        self.assertFalse((self.root / "build/releases/stale-runner-scope").exists())
        self.assertTrue(captured_source_state(self.root).clean)
        self.assertNotEqual(captured_source_state(self.root), captured_source)

    async def test_review_scope_is_unavailable_without_both_startup_capabilities(self) -> None:
        for options in ({}, {"allow_checks": True}, {"allow_exports": True}):
            with self.subTest(options=options):
                async with Client(create_server(self.root, **options), mode="legacy") as client:
                    result = await client.call_tool(
                        "prepare_review_scope",
                        {
                            "release_id": "disabled",
                            "project_ids": [self.fixture.project_id],
                        },
                    )
                self.assertTrue(result.is_error)
        self.assertFalse((self.root / "build/releases/disabled").exists())


if __name__ == "__main__":
    unittest.main()
