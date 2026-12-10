"""Exercise MCP workflow policy with real fixtures and explicitly synthetic native evidence."""

from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo import mcp_workflow as workflow
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CommandEvidence,
    ReleaseClass,
    ReleaseStatus,
)
from kicad_tooling.hwrepo.release_contract_models import EvidenceFile
from kicad_tooling.hwrepo.release_operation_models import ReleasePreparationFailureReceipt
from kicad_tooling.hwrepo.static_pipeline_models import RepositoryStaticPipelineRequest
from tests.contract_coach_support import FakeRunner
from tests.mcp_workflow_support import McpWorkflowFixture, runner_report
from tests.support import captured_source_state

pytestmark = pytest.mark.slow


class McpWorkflowTests(McpWorkflowFixture):
    def test_diagnosis_runs_selected_checks_and_preserves_full_receipt(self) -> None:
        report = workflow.diagnose_project(self.root, "controller")
        self.assertEqual(report.status, "PASS", report.findings)
        receipt = Path(report.run_directory)
        self.assertTrue(receipt.is_relative_to(self.root / "build/diagnostics"))
        self.assertTrue((receipt / "portable.json").is_file())
        self.assertEqual(json.loads((receipt / "run.json").read_text())["status"], "PASS")
        self.assertFalse(report.build_authorized)
        second = workflow.diagnose_project(self.root, "controller")
        self.assertNotEqual(report.run_directory, second.run_directory)

    def test_import_diagnosis_retains_preview_without_importing(self) -> None:
        source = self.root / "examples/projects/controller/kicad/controller.kicad_pro"
        report = workflow.diagnose_import(self.root, source, "incoming", "kicad-10.0.0")
        self.assertEqual(report.status, "PASS", report.findings)
        self.assertTrue((Path(report.run_directory) / "import-preview.json").is_file())
        self.assertFalse((self.root / "projects/incoming").exists())

    def test_rescue_stays_unverified_when_peer_manifest_is_malformed(self) -> None:
        (self.root / "examples/projects/passive-signal-reference/project.json").write_text("{bad")
        report = workflow.rescue_project(self.root, "controller")
        self.assertEqual(report.status, "UNVERIFIED_GLOBAL")
        self.assertEqual(report.local_inspection, "CLEAR")
        self.assertFalse(report.ci_eligible)
        self.assertFalse(report.release_eligible)
        self.assertTrue((Path(report.run_directory) / "diagnosis.json").is_file())

    def test_receipt_parent_links_and_artifact_scope_fail_before_execution(self) -> None:
        with patch(
            "kicad_tooling.hwrepo.mcp_workflow.diagnostics.diagnose_project_request"
        ) as execute:
            for path in ("README.md", "../outside.json", str(self.root / "README.md")):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    workflow.diagnose_project(self.root, "controller", path)
            with self.assertRaisesRegex(ValueError, "requires"):
                workflow.diagnose_project(self.root, "controller", bom="build/bom.csv")
            execute.assert_not_called()
        if hasattr(Path, "symlink_to"):
            outside = self.root.parent / "outside"
            outside.mkdir()
            try:
                (self.root / "build").symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("Directory symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "Linked"):
                workflow.diagnose_project(self.root, "controller")
            self.assertEqual(list(outside.iterdir()), [])

    def test_diagnostic_crash_is_recorded_and_propagated(self) -> None:
        with (
            patch(
                "kicad_tooling.hwrepo.mcp_workflow.diagnostics.diagnose_project_request",
                side_effect=RuntimeError("Synthetic crash"),
            ),
            self.assertRaisesRegex(RuntimeError, "Synthetic crash"),
        ):
            workflow.diagnose_project(self.root, "controller")
        receipt = next((self.root / "build/diagnostics").iterdir())
        self.assertIn("Synthetic crash", (receipt / "error.txt").read_text())
        self.assertEqual(json.loads((receipt / "run.json").read_text())["status"], "ERROR")

    def test_scope_uses_real_selection_and_routes_full_scope_through_typed_pipeline(self) -> None:
        report = workflow.check_scope(self.root, project_ids=("controller",))
        self.assertEqual(report.status, "PASS")
        self.assertEqual(report.report.projects, ("controller",))
        self.assertTrue((Path(report.run_directory) / "scope.json").is_file())
        with patch(
            "kicad_tooling.hwrepo.mcp_workflow.run_portable_pipeline",
            return_value=report.report,
        ) as pipeline:
            workflow.check_scope(self.root)
            pipeline.assert_called_once_with(
                self.root,
                RepositoryStaticPipelineRequest(workers=1),
            )
        with self.assertRaisesRegex(ValueError, "Unknown product"):
            workflow.check_scope(self.root, product_ids=("missing-product",))

    def test_contract_inspection_is_unreviewed_and_stale_evidence_is_blocked(self) -> None:
        fixture = self.contract_fixture()
        path = fixture.native.relative_to(fixture.root).as_posix() + "/summary.json"
        report = workflow.inspect_contract(fixture.root, fixture.project_id, path)
        self.assertEqual(report.status, "READY_FOR_REVIEW", report.issues)
        self.assertEqual(report.review_state, "UNREVIEWED")
        self.assertFalse(report.electrical_coverage)
        schematic = fixture.root / "examples/projects/controller/kicad/controller.kicad_sch"
        schematic.write_text(schematic.read_text() + "\n")
        stale = workflow.inspect_contract(fixture.root, fixture.project_id, path)
        self.assertEqual(stale.status, "BLOCKED")
        self.assertIn("source", " ".join(stale.issues))

    def test_contract_capture_uses_fixed_runner_and_preserves_contract(self) -> None:
        fixture = self.contract_fixture()
        contract = fixture.root / "examples/projects/controller/tests/contract.json"
        before = contract.read_bytes()
        runner = FakeRunner("10.0.0")
        with patch(
            "kicad_tooling.hwrepo.mcp_workflow.contract_coach.LocalNetlistRunner",
            return_value=runner,
        ) as create:
            report = workflow.capture_contract(fixture.root, fixture.project_id, "local")
        create.assert_called_once_with("kicad-cli")
        self.assertEqual(report.status, "READY_FOR_REVIEW", report.issues)
        self.assertTrue((Path(report.receipt_dir) / "report.json").is_file())
        self.assertEqual(contract.read_bytes(), before)
        with self.assertRaisesRegex(ValueError, "Unknown native runner"):
            workflow.capture_contract(fixture.root, fixture.project_id, "shell")

    def test_native_summary_sibling_symlink_is_rejected_before_read(self) -> None:
        fixture = self.contract_fixture()
        path = fixture.native / "netlist.xml"
        outside = fixture.root.parent / "private.xml"
        outside.write_text("private")
        path.unlink()
        try:
            path.symlink_to(outside)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "Linked"):
            workflow.inspect_contract(
                fixture.root,
                fixture.project_id,
                (fixture.native / "summary.json").relative_to(fixture.root).as_posix(),
            )

    def test_prepare_review_reuses_real_candidate_gate_with_synthetic_native_evidence(self) -> None:
        fixture = self.release_fixture()

        def copy_native(
            _root,
            _project,
            output,
            _cli,
            _dependencies,
            export_only=False,
            **_kwargs,
        ):
            self.assertFalse(export_only)
            shutil.copytree(fixture.native_path.parent, output)

        with (
            patch("kicad_tooling.hwrepo.mcp_release_workflow.doctor", return_value=runner_report()),
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.cli_executable", return_value="kicad-cli"
            ),
            patch("kicad_tooling.hwrepo.release_preparation.run_native", side_effect=copy_native),
        ):
            report = workflow.prepare_review(
                fixture.root, fixture.project_id, "mcp-review", "local"
            )
        self.assertEqual(report.release_class, ReleaseClass.ENGINEERING_REVIEW)
        self.assertEqual(report.status, ReleaseStatus.CANDIDATE)
        self.assertIsNone(report.approval)
        self.assertEqual(
            workflow.check_release(fixture.root, "build/releases/mcp-review/manifest.json").status,
            "PASS",
        )
        with self.assertRaisesRegex(ValueError, "already exists"):
            workflow.prepare_review(fixture.root, fixture.project_id, "mcp-review")
        (fixture.root / "README.md").write_text("Changed source\n")
        with self.assertRaisesRegex(ValueError, "clean checkout"):
            workflow.prepare_review(fixture.root, fixture.project_id, "dirty-review")

    def test_container_prepare_captures_progress_and_reads_retained_manifest(self) -> None:
        fixture = self.release_fixture()

        def run(root, argv, timeout):
            self.assertIn("kicad_tooling.release", argv)
            self.assertIn("engineering_review", argv)
            self.assertNotIn("--cli", argv)
            output = root / "build/releases/container-review"
            output.mkdir(parents=True)
            write_model(
                output / "manifest.json",
                fixture.manifest.model_copy(
                    update={
                        "release_id": "container-review",
                    }
                ),
            )
            return CommandEvidence(
                argv=argv,
                started_utc="2026-01-01T00:00:00Z",
                returncode=0,
                stdout="Pip progress is not JSON\n",
            )

        with (
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.doctor",
                return_value=runner_report("container"),
            ),
            patch("kicad_tooling.hwrepo.mcp_release_workflow.run_command", side_effect=run),
        ):
            result = workflow.prepare_review(
                fixture.root, fixture.project_id, "container-review", "container"
            )
        self.assertEqual(
            result, fixture.manifest.model_copy(update={"release_id": "container-review"})
        )
        receipt = read_model(
            fixture.root / "build/releases/container-review.command.json", CommandEvidence
        )
        self.assertIn("not JSON", receipt.stdout)

    def test_prepare_failure_retains_source_bound_partial_output_receipt(self) -> None:
        fixture = self.release_fixture()
        partial = b"synthetic native command output\n"

        def fail_native(_root, _project, output, _cli, _dependencies, export_only=False, **_kwargs):
            self.assertFalse(export_only)
            output.mkdir(parents=True)
            (output / "command.log").write_bytes(partial)
            raise ValueError("Synthetic native failure")

        with (
            patch("kicad_tooling.hwrepo.mcp_release_workflow.doctor", return_value=runner_report()),
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.cli_executable", return_value="kicad-cli"
            ),
            patch("kicad_tooling.hwrepo.release_preparation.run_native", side_effect=fail_native),
            self.assertRaisesRegex(ValueError, "preparation-failure.json") as failure,
        ):
            workflow.prepare_review(fixture.root, fixture.project_id, "native-failed", "local")

        output = fixture.root / "build/releases/native-failed"
        receipt = read_model(output / "preparation-failure.json", ReleasePreparationFailureReceipt)
        retained = EvidenceFile(
            path=f"build/releases/native-failed/native/{fixture.project_id}/command.log",
            sha256=digest(output / "native" / fixture.project_id / "command.log"),
        )
        self.assertIn(
            "partial outputs remain under build/releases/native-failed", str(failure.exception)
        )
        self.assertEqual(receipt.source, captured_source_state(fixture.root))
        self.assertEqual(receipt.release_id, "native-failed")
        self.assertEqual(receipt.output, "build/releases/native-failed")
        self.assertEqual(receipt.failure, "ValueError: Synthetic native failure")
        portable = EvidenceFile(
            path="build/releases/native-failed/portable.json",
            sha256=digest(output / "portable.json"),
        )
        self.assertCountEqual(receipt.retained_outputs, (portable, retained))
        self.assertTrue(receipt.retained_output_inventory_complete)
        self.assertFalse((output / "manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
