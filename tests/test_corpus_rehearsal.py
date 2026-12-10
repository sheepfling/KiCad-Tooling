"""Source identity and installed-package boundaries for the corpus rehearsal."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from kicad_tooling.hwrepo.rehearsal_models import (
    CORPUS_INVENTORY_ADAPTER,
    CORPUS_QUEUE_ADAPTER,
    REHEARSAL_RESULT_ADAPTER,
    REHEARSAL_STAGE_RECEIPT_ADAPTER,
    REHEARSAL_SUMMARY_ADAPTER,
    TOOL_REPORT_ADAPTER,
    CorpusGroup,
    CorpusInventory,
)
from scripts import rehearse_corpus as rehearsal


class CorpusRehearsalTests(unittest.TestCase):
    def test_inventory_kind_rejects_values_with_no_scan_semantics(self) -> None:
        for kind in ("directory", "hardlink", "unknown"):
            with self.subTest(kind=kind), self.assertRaises(ValidationError):
                CORPUS_INVENTORY_ADAPTER.validate_python(
                    {"files": [{"path": "board.kicad_pro", "kind": kind}]}, strict=True
                )

    def test_queue_source_kind_is_limited_to_supported_inventory_shapes(self) -> None:
        group: CorpusGroup = {
            "id": "snapshot",
            "inventory_path": "inventory.json",
            "inventory_sha256": "a" * 64,
            "source_kind": "git_snapshot",
            "directory": "snapshot",
            "revision": "test-revision",
        }
        queue = {"fixtures": [], "groups": [group]}
        self.assertEqual(
            CORPUS_QUEUE_ADAPTER.validate_python(queue, strict=True)["groups"][0]["source_kind"],
            "git_snapshot",
        )
        invalid_group = {**group, "source_kind": "archive_extract"}
        with self.assertRaises(ValidationError):
            CORPUS_QUEUE_ADAPTER.validate_python(
                {"fixtures": [], "groups": [invalid_group]}, strict=True
            )

    def test_tool_status_is_open_but_preserved_and_nonblank(self) -> None:
        observed = "FUTURE_TOOL_STATUS "
        report = TOOL_REPORT_ADAPTER.validate_python({"status": observed}, strict=True)
        self.assertEqual(report["status"], observed)
        with self.assertRaises(ValidationError):
            TOOL_REPORT_ADAPTER.validate_python({"status": "  \n"}, strict=True)

    def test_rehearsal_receipt_and_lifecycle_states_are_typed(self) -> None:
        stage_receipt = {
            "stage": "verify",
            "command": ["python", "-I", "-m", "kicad_tooling"],
            "returncode": 1,
            "status": "NEW_UPSTREAM_DISPOSITION",
            "parse_error": None,
            "elapsed_seconds": 0.5,
            "run_directory": None,
            "findings": [],
        }
        validated_stage = REHEARSAL_STAGE_RECEIPT_ADAPTER.validate_python(
            stage_receipt, strict=True
        )
        self.assertEqual(validated_stage["status"], "NEW_UPSTREAM_DISPOSITION")
        with self.assertRaises(ValidationError):
            REHEARSAL_STAGE_RECEIPT_ADAPTER.validate_python(
                {**stage_receipt, "stage": "package"}, strict=True
            )

        fixture = {
            "id": "board",
            "ready": True,
            "group_id": "snapshot",
            "relative_path": "board/board.kicad_pro",
            "repository": "example/board",
        }
        stage = {**stage_receipt, "report": {"status": "NEW_UPSTREAM_DISPOSITION"}}
        result = {
            "fixture": fixture,
            "source_revision": "captured-revision",
            "build_authorized": False,
            "stages": [stage],
            "status": "RECORDED",
        }
        self.assertEqual(
            REHEARSAL_RESULT_ADAPTER.validate_python(result, strict=True)["status"], "RECORDED"
        )
        with self.assertRaises(ValidationError):
            REHEARSAL_RESULT_ADAPTER.validate_python({**result, "status": "PASS"}, strict=True)
        with self.assertRaises(ValidationError):
            REHEARSAL_RESULT_ADAPTER.validate_python(
                {**result, "build_authorized": True}, strict=True
            )

        summary = {
            "status": "INCOMPLETE",
            "completed": 1,
            "selected": 1,
            "build_authorized": False,
            "results": [result],
            "not_exercised": [],
        }
        self.assertEqual(
            REHEARSAL_SUMMARY_ADAPTER.validate_python(summary, strict=True)["status"],
            "INCOMPLETE",
        )
        with self.assertRaises(ValidationError):
            REHEARSAL_SUMMARY_ADAPTER.validate_python(
                {**summary, "status": "RUNNER_ERROR"}, strict=True
            )

    def test_recorded_run_still_reports_unexercised_engineering_stages(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rehearsal.write_report(
                root,
                {
                    "status": "RECORDED",
                    "selected": 1,
                    "completed": 1,
                    "results": [
                        {
                            "fixture": {"id": "board", "repository": "example/board"},
                            "stages": [{"stage": "native", "status": "PASS"}],
                        }
                    ],
                },
            )
            report = (root / "REPORT.md").read_text()
            self.assertIn("NOT_RUN", report)
            self.assertIn("transient_and_frequency_simulations", report)
            self.assertIn("release_revision_package_and_restore", report)

    def test_inventory_rejects_changed_and_extra_source_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "sources/board"
            source.mkdir(parents=True)
            board = source / "board.kicad_pro"
            board.write_text("original")
            inventory: CorpusInventory = {
                "inventory_complete": True,
                "files": [
                    {"path": board.name, "kind": "file", "sha256": rehearsal.digest(board)},
                ],
            }
            rehearsal.save(root / "inventory.json", inventory)
            group: CorpusGroup = {
                "id": "board-source",
                "inventory_path": "inventory.json",
                "directory": "sources/board",
                "source_kind": "git_snapshot",
                "inventory_sha256": rehearsal.signature(inventory),
                "revision": "synthetic-revision",
            }
            self.assertEqual(rehearsal.verify_group(root, group), [])
            board.write_text("changed")
            (source / "extra.txt").write_text("extra")
            problems = rehearsal.verify_group(root, group)
            self.assertIn("Missing/changed: board.kicad_pro", problems)
            self.assertIn("Uninventoried: extra.txt", problems)
            self.assertEqual(board.read_text(), "changed")

    def test_inventory_digest_must_be_a_sha256_value(self) -> None:
        with self.assertRaises(ValidationError):
            CORPUS_INVENTORY_ADAPTER.validate_python(
                {"files": [{"path": "board.kicad_pro", "sha256": "unverified"}]},
                strict=True,
            )

    def test_inventory_observes_symlinks_without_following_them(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "snapshot").mkdir()
            (root / "snapshot/link").symlink_to("../../outside")
            inventory: CorpusInventory = {
                "inventory_complete": True,
                "files": [
                    {"path": "link", "kind": "symlink", "target": "../../outside"},
                ],
            }
            rehearsal.save(root / "inventory.json", inventory)
            group: CorpusGroup = {
                "id": "symlink-source",
                "inventory_path": "inventory.json",
                "directory": "snapshot",
                "source_kind": "git_snapshot",
                "inventory_sha256": rehearsal.signature(inventory),
                "revision": "synthetic-revision",
            }
            self.assertEqual(rehearsal.verify_group(root, group), [])
            with self.assertRaisesRegex(ValueError, "Linked repository path"):
                rehearsal.inside(root, "snapshot/link/file.kicad_pro")
            with self.assertRaises(ValueError):
                rehearsal.inside(root, "../outside")

    def test_command_uses_isolated_installed_module_and_external_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            observed_status = "FUTURE_TOOL_STATUS "
            completed = subprocess.CompletedProcess(
                [], 1, json.dumps({"status": observed_status}), ""
            )
            with patch.object(rehearsal.subprocess, "run", return_value=completed) as execute:
                report = rehearsal.run(
                    root, "verify", root / "project", "verify", "--project", "example"
                )
            argv = execute.call_args.args[0]
            self.assertEqual(argv[1:5], ["-I", "-B", "-m", "kicad_tooling"])
            self.assertNotIn("PYTHONPATH", execute.call_args.kwargs["env"])
            self.assertEqual(report["returncode"], 1)
            self.assertIsNone(report["parse_error"])
            self.assertEqual(report["status"], observed_status)
            self.assertEqual(
                json.loads((root / "verify.json").read_text())["status"], observed_status
            )


if __name__ == "__main__":
    unittest.main()
