"""Mutation tests for product policy. Synthetic fixtures are not engineering proof."""

from __future__ import annotations

import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from kicad_tooling.hwrepo.contracts import repo_path
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.generation import (
    generate,
    snapshot,
    verify_snapshot,
)
from kicad_tooling.hwrepo.product import (
    check_project_netlist,
)
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_selection,
)
from kicad_tooling.hwrepo.repository import (
    cad_dependencies,
    check_repository,
    ephemeral,
    unmanaged_artifact,
)
from kicad_tooling.lint_registry import reviewed_value
from tests.product_test_support import ProductFixture


class ProductSourceTests(ProductFixture):
    def test_direct_kicad_validator_cannot_bypass_product_policy(self):
        from kicad_tooling.validate import validate

        root = self.stage()
        self.data["connections"][0]["to"] = "missing"
        (root / "examples/products/status-indicator-system/product.json").write_text(
            json.dumps(self.data), encoding="utf-8"
        )
        subprocess.run(["git", "init", "--quiet", "--initial-branch=master"], cwd=root, check=True)
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=KiCad Tooling Tests",
                "-c",
                "user.email=kicad-tooling-tests@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "synthetic validation fixture",
            ],
            cwd=root,
            check=True,
        )
        with patch("kicad_tooling.hwrepo.native_project_validation.execute") as execute:
            result = validate(
                root,
                root / "output",
                "must-not-run",
                Path("examples/projects/arduino-uno-status-led/project.json"),
            )
        self.assertEqual(result.status, "FAIL")
        self.assertEqual(result.checks["product_policy"].status, "FAIL")
        execute.assert_not_called()

    def test_generation_does_not_write_invalid_product(self):
        root = self.stage()
        self.data["connections"][0]["to"] = "missing"
        (root / "examples/products/status-indicator-system/product.json").write_text(
            json.dumps(self.data), encoding="utf-8"
        )
        with self.assertRaises(ValueError):
            generate(root)
        self.assertFalse((root / "generated").exists())

    def test_gitignore_matches_the_repository_hygiene_boundary(self):
        for ignored in (
            "Thumbs.db",
            "Desktop.ini",
            ".DS_Store",
            ".vscode/settings.json",
            "~$budget.xlsx",
            "handoff/review-notes.docx",
            "capture/schematic.png",
            "meeting/demo.mp4",
            "downloads/vendor.zip",
            "install/kicad.msi",
            "generated/product/a/STANDARD.bom.csv",
            "schemas/product-v1.schema.json",
        ):
            with self.subTest(ignored=ignored):
                result = subprocess.run(
                    ["git", "check-ignore", "--no-index", "-q", "--", ignored],
                    cwd=self.root,
                    check=False,
                )
                self.assertEqual(result.returncode, 0)
        for source in (
            "examples/projects/controller/kicad/controller.kicad_pro",
            "docs/released-drawing.pdf",
            "mechanical/enclosure.step",
            "mechanical/outline.dxf",
        ):
            with self.subTest(source=source):
                result = subprocess.run(
                    ["git", "check-ignore", "--no-index", "-q", "--", source],
                    cwd=self.root,
                    check=False,
                )
                self.assertEqual(result.returncode, 1)

    def test_governance_placeholders_do_not_count_as_review(self):
        for value in (
            "replace-with-reviewer",
            "replace_with_reviewer",
            "https://example.invalid/evidence",
            "unknown",
        ):
            self.assertFalse(reviewed_value(value))

    def test_linked_source_root_rejected(self):
        directory = self.temp / "real"
        directory.mkdir()
        try:
            (self.temp / "linked").symlink_to(directory, target_is_directory=True)
        except OSError:
            self.skipTest("Host does not allow creating symlinks")
        with self.assertRaisesRegex(ValueError, "Linked"):
            repo_path(self.temp, "linked/file")

    def test_machine_local_cad_paths_and_unknown_variables(self):
        path = self.temp / "fp-lib-table"
        for value in (
            "C:/parts/private.pretty",
            "/home/parts/local.pretty",
            "${MY_LIBRARY}/part.pretty",
        ):
            with self.subTest(value=value):
                path.write_text(f'(uri "{value}")', encoding="utf-8")
                self.assertTrue(
                    cad_dependencies(self.temp, path, self.temp, "10", frozenset(), frozenset())
                )
        path.write_text('(uri "${KICAD10_FOOTPRINT_DIR}/Connector.pretty")', encoding="utf-8")
        self.assertEqual(
            cad_dependencies(self.temp, path, self.temp, "10", frozenset(), frozenset()), []
        )

    def test_native_netlist_identity_adapter(self):
        root = ET.Element("export")
        components = ET.SubElement(root, "components")
        for member in self.data["assemblies"][1]["members"]:
            component = ET.SubElement(components, "comp", ref=member["ref"])
            fields = ET.SubElement(component, "fields")
            ET.SubElement(fields, "field", name="PART_ID").text = member["item"]
        path = self.temp / "unit-only-netlist.xml"
        ET.ElementTree(root).write(path)
        project_configuration_selection = capture_project_configuration_selection(
            self.root,
            ("arduino-uno-status-led",),
        )
        captured_project = project_configuration_selection.project("arduino-uno-status-led")
        assert captured_project is not None

        def reject_reopening_selected_project(root: Path, config_path: str):
            if config_path == captured_project.project.config:
                raise AssertionError("netlist identity reopened captured project configuration")
            return load_config(root, config_path)

        with patch(
            "kicad_tooling.hwrepo.product_validation.load_config",
            side_effect=reject_reopening_selected_project,
        ):
            self.assertEqual(
                check_project_netlist(
                    self.root,
                    "arduino-uno-status-led",
                    path,
                    project_configuration_selection=project_configuration_selection,
                ).status,
                "PASS",
            )
        root.find("./components/comp/fields/field").text = "wrong-part"
        ET.ElementTree(root).write(path)
        with self.assertRaisesRegex(ValueError, "PART_ID mismatch"):
            check_project_netlist(self.root, "arduino-uno-status-led", path)

    def test_repository_gate_rejects_force_added_unmanaged_artifact(self):
        completed = subprocess.CompletedProcess(
            args=("git", "ls-files"),
            returncode=0,
            stdout="docs/meeting-notes.docx\0references/planning-packet.zip\0",
            stderr="",
        )
        with patch("kicad_tooling.hwrepo.repository.subprocess.run", return_value=completed):
            report = check_repository(self.root)
        self.assertEqual(report.status, "FAIL")
        self.assertIn("TRACKED_UNMANAGED_ARTIFACT: docs/meeting-notes.docx", report.issues)
        self.assertIn("TRACKED_UNMANAGED_ARTIFACT: references/planning-packet.zip", report.issues)

    def test_review_snapshot_hashes_and_write_once(self):
        root = self.stage()
        output = root / "build/review"

        def fake_git(_root, *argv, **_kwargs):
            return (
                "a" * 40
                if "rev-parse" in argv
                else " M examples/products/status-indicator-system/product.json"
            )

        with patch("kicad_tooling.hwrepo.generation.git_output", side_effect=fake_git):
            manifest = snapshot(root, output)
            self.assertFalse(manifest.working_tree_clean)
            self.assertEqual(manifest.checks["kicad"], "NOT_RUN")
            self.assertFalse(manifest.build_authorized)
            self.assertEqual(verify_snapshot(output).status, "PASS")
            with self.assertRaises(FileExistsError):
                snapshot(root, output)
        (output / "examples/products/status-indicator-system/build/STANDARD.bom.csv").write_text(
            "tampered", encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            verify_snapshot(output)

    def test_review_snapshot_rejects_source_change_during_capture(self):
        from kicad_tooling.hwrepo import generation

        root = self.stage()
        output = root / "build/review"
        source = root / "docs/README.md"
        original_digest = generation.file_digest
        changed = False

        def change_after_hash(path):
            nonlocal changed
            result = original_digest(path)
            if path.resolve() == source.resolve() and not changed:
                changed = True
                source.write_bytes(source.read_bytes() + b"\nchanged during snapshot capture\n")
            return result

        def fake_git(_root, *argv, **_kwargs):
            return "a" * 40 if "rev-parse" in argv else ""

        with (
            patch("kicad_tooling.hwrepo.generation.file_digest", side_effect=change_after_hash),
            patch("kicad_tooling.hwrepo.generation.git_output", side_effect=fake_git),
            self.assertRaisesRegex(ValueError, "source inventory changed during capture"),
        ):
            snapshot(root, output)

        self.assertTrue(changed)
        self.assertFalse(output.exists())

    def test_review_snapshot_rejects_commit_change_during_capture(self):
        root = self.stage()
        output = root / "build/review"
        commit_reads = 0

        def change_commit(_root, *argv, **_kwargs):
            nonlocal commit_reads
            if "rev-parse" in argv:
                commit_reads += 1
                return "a" * 40 if commit_reads == 1 else "b" * 40
            return ""

        with (
            patch("kicad_tooling.hwrepo.generation.git_output", side_effect=change_commit),
            self.assertRaisesRegex(ValueError, "repository identity changed during capture"),
        ):
            snapshot(root, output)

        self.assertEqual(commit_reads, 2)
        self.assertFalse(output.exists())

    def test_standalone_board_identity_catches_swapped_part_ids_without_a_product(self):
        repository = self.stage()
        directory = repository / "projects/standalone-led"
        shutil.copytree(repository / "examples/projects/arduino-uno-status-led", directory)
        manifest = json.loads((directory / "project.json").read_text())
        manifest["id"] = "standalone-led"
        (directory / "project.json").write_text(json.dumps(manifest), encoding="utf-8")
        discovery_path = repository / "catalog/projects.json"
        discovery = json.loads(discovery_path.read_text())
        discovery["project_roots"] = ["projects"]
        discovery_path.write_text(json.dumps(discovery), encoding="utf-8")
        (repository / "catalog/products.json").write_text(
            json.dumps({"schema_version": "1", "products": []}), encoding="utf-8"
        )
        root = ET.Element("export")
        components = ET.SubElement(root, "components")
        fields_by_ref = {}
        for member in self.data["assemblies"][1]["members"]:
            component = ET.SubElement(components, "comp", ref=member["ref"])
            fields = ET.SubElement(component, "fields")
            field = ET.SubElement(fields, "field", name="PART_ID")
            field.text = member["item"]
            fields_by_ref[member["ref"]] = field
        path = self.temp / "unit-only-netlist.xml"
        ET.ElementTree(root).write(path)
        self.assertEqual(check_project_netlist(repository, "standalone-led", path).status, "PASS")
        fields_by_ref["D1"].text, fields_by_ref["R1"].text = (
            fields_by_ref["R1"].text,
            fields_by_ref["D1"].text,
        )
        ET.ElementTree(root).write(path)
        with self.assertRaisesRegex(ValueError, "PART_ID mismatch"):
            check_project_netlist(repository, "standalone-led", path)

    def test_tracked_local_state_classification(self):
        for value in (
            "examples/projects/a.kicad_prl",
            "examples/projects/~a.lck",
            "examples/projects/a-backups/a.zip",
            "build/bom.csv",
            "tools/__pycache__/a.pyc",
            "Desktop.ini",
            ".vscode/settings.json",
        ):
            self.assertTrue(ephemeral(value), value)
        for value in (
            "examples/projects/a.kicad_pro",
            "libraries/a.kicad_sym",
            "generated/product/a/STANDARD.bom.csv",
        ):
            self.assertFalse(ephemeral(value), value)

    def test_unmanaged_artifacts_are_rejected_but_engineering_records_remain_available(self):
        for value in (
            "handoff/review-notes.docx",
            "capture/schematic.png",
            "meeting/demo.mp4",
            "downloads/vendor.zip",
            "install/kicad.msi",
        ):
            self.assertTrue(unmanaged_artifact(value), value)
        for value in (
            "docs/released-drawing.pdf",
            "mechanical/enclosure.step",
            "mechanical/outline.dxf",
            "catalog/parts.json",
        ):
            self.assertFalse(unmanaged_artifact(value), value)

    def test_windows_posix_traversal_and_case_paths(self):
        for value in (
            "C:/private/model.step",
            "C:relative.step",
            "//server/share",
            "/tmp/file",
            "../escape",
            "a/../b",
            "a\\b",
            "a//b",
            "NUL.txt",
            "a./file",
            "a?b",
            "a|b",
            ".",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                repo_path(self.temp, value)
        (self.temp / "Case.txt").write_text("test", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "case mismatch"):
            repo_path(self.temp, "case.txt")
