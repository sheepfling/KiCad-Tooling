"""Atomic publication and freshness boundaries for parts-picker receipts."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kicad_tooling.hwrepo import part_picker_publication
from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.part_picker_publication import prepare_picker_receipt
from kicad_tooling.hwrepo.part_selection_models import PartPickerReport
from kicad_tooling.hwrepo.parts_workflow import planned_receipt
from kicad_tooling.hwrepo.project_models import ProjectConfig
from tests.support import reference_root
from tests.test_part_picker import PartPickerTests, PickerRunner
from tests.test_parts_extensions import PartsExtensionsTests


class _FailedVersionRunner(PickerRunner):
    def version(self, root: Path, config: ProjectConfig) -> CommandEvidence:
        evidence = super().version(root, config)
        return evidence.model_copy(update={"returncode": 1, "stderr": "no native CLI"})


class PartPickerPublicationTests(unittest.TestCase):
    def setUp(self) -> None:
        fixture = PartPickerTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.root = fixture.root

    def output(self) -> Path:
        return self.root / "build/parts/picker-publication"

    def assert_no_stage(self, output: Path) -> None:
        siblings = tuple(output.parent.glob(f".{output.name}.*"))
        self.assertEqual(siblings, ())

    def test_success_receipt_rebases_paths_and_publishes_exact_inventory(self) -> None:
        output = self.output()
        report = prepare_picker_receipt(self.root, self.fixture.project_id, output, PickerRunner())

        self.assertEqual(report.status, "READY", report.issues)
        self.assertEqual(Path(report.receipt_dir), output)
        self.assertIsNotNone(report.evidence)
        assert report.evidence is not None
        self.assertEqual(Path(report.evidence.receipt_dir or ""), output)
        self.assertTrue((output / "selection-draft.json").is_file())
        self.assertEqual(
            {path.name for path in output.iterdir()},
            {
                "version.command.json",
                "netlist.command.json",
                "netlist.xml",
                "selection-draft.json",
                "report.json",
                "report.txt",
                "index.html",
            },
        )
        self.assertEqual(read_model(output / "report.json", type(report)), report)
        self.assert_no_stage(output)

    def test_source_change_during_render_publishes_blocked_receipt_without_draft(self) -> None:
        output = self.output()
        catalog = self.fixture.catalog_path
        original_render = part_picker_publication.render_picker
        changed = False

        def change_catalog(report: PartPickerReport) -> str:
            nonlocal changed
            page = original_render(report)
            if not changed and report.status != "BLOCKED":
                changed = True
                catalog.write_bytes(catalog.read_bytes() + b"\n")
            return page

        with patch(
            "kicad_tooling.hwrepo.part_picker_publication.render_picker",
            side_effect=change_catalog,
        ):
            report = prepare_picker_receipt(
                self.root, self.fixture.project_id, output, PickerRunner()
            )

        self.assertEqual(report.status, "BLOCKED")
        self.assertIsNone(report.selection_template)
        self.assertTrue(any("changed before publication" in issue for issue in report.issues))
        self.assertFalse((output / "selection-draft.json").exists())
        self.assertEqual(read_model(output / "report.json", type(report)), report)
        self.assertNotIn("<form", (output / "index.html").read_text(encoding="utf-8"))
        self.assertTrue((output / "netlist.xml").is_file())
        self.assert_no_stage(output)

    def test_saved_native_evidence_change_during_render_blocks_choices(self) -> None:
        context = PartsExtensionsTests()
        context.setUp()
        self.addCleanup(context.doCleanups)
        context.use_picker()
        self.root = context.root
        output = self.output()
        summary = self.root / "build/native/controller/summary.json"
        original_render = part_picker_publication.render_picker
        changed = False

        def change_summary(report: PartPickerReport) -> str:
            nonlocal changed
            page = original_render(report)
            if not changed and report.status != "BLOCKED":
                changed = True
                summary.write_bytes(summary.read_bytes() + b"\n")
            return page

        with patch(
            "kicad_tooling.hwrepo.part_picker_publication.render_picker",
            side_effect=change_summary,
        ):
            report = prepare_picker_receipt(
                self.root,
                "controller",
                output,
                PickerRunner(),
                Path("build/native/controller/summary.json"),
            )

        self.assertEqual(report.status, "BLOCKED")
        self.assertIsNone(report.selection_template)
        self.assertTrue(any("Saved native summary" in issue for issue in report.issues))
        self.assertFalse((output / "selection-draft.json").exists())
        self.assertEqual(read_model(output / "report.json", type(report)), report)
        self.assert_no_stage(output)

    def test_staged_page_tampering_removes_stage_and_reserved_receipt(self) -> None:
        output = self.output()
        from kicad_tooling.hwrepo import part_picker_publication

        save = part_picker_publication.save_picker

        def tamper(path: Path, report: PartPickerReport) -> None:
            save(path, report)
            if report.status != "BLOCKED":
                (path / "index.html").write_text("tampered", encoding="utf-8")

        with (
            patch("kicad_tooling.hwrepo.part_picker_publication.save_picker", side_effect=tamper),
            self.assertRaisesRegex(ValueError, "page differs"),
        ):
            prepare_picker_receipt(self.root, self.fixture.project_id, output, PickerRunner())

        self.assertFalse(output.exists())
        self.assert_no_stage(output)

    def test_render_failure_removes_stage_and_reserved_receipt(self) -> None:
        output = self.output()
        from kicad_tooling.hwrepo import part_picker_publication

        save = part_picker_publication.save_picker

        def fail_after_partial_write(path: Path, report: PartPickerReport) -> None:
            save(path, report)
            raise OSError("simulated picker page write failure")

        with (
            patch(
                "kicad_tooling.hwrepo.part_picker_publication.save_picker",
                side_effect=fail_after_partial_write,
            ),
            self.assertRaisesRegex(OSError, "simulated picker page"),
        ):
            prepare_picker_receipt(self.root, self.fixture.project_id, output, PickerRunner())

        self.assertFalse(output.exists())
        self.assert_no_stage(output)

    def test_blocked_native_capture_keeps_command_diagnostic_without_draft(self) -> None:
        output = self.output()
        report = prepare_picker_receipt(
            self.root, self.fixture.project_id, output, _FailedVersionRunner()
        )

        self.assertEqual(report.status, "BLOCKED")
        self.assertIsNone(report.selection_template)
        self.assertTrue((output / "version.command.json").is_file())
        self.assertFalse((output / "selection-draft.json").exists())
        self.assertEqual(read_model(output / "report.json", type(report)), report)
        self.assertNotIn("<form", (output / "index.html").read_text(encoding="utf-8"))
        self.assert_no_stage(output)


class PlannedReceiptTests(unittest.TestCase):
    def test_planned_receipt_validates_build_boundary_without_reserving_directory(self) -> None:
        with tempfile.TemporaryDirectory(prefix="planned-picker-") as temporary:
            root = Path(temporary) / "checkout"
            shutil.copytree(reference_root(), root, ignore=shutil.ignore_patterns(".git"))
            output = planned_receipt(root, "controller", Path("build/parts/review"))
            self.assertEqual(output, (root / "build/parts/review").resolve())
            self.assertFalse(output.exists())
            with self.assertRaisesRegex(ValueError, "ignored build"):
                planned_receipt(
                    root, "controller", Path("examples/projects/controller/docs/review")
                )
