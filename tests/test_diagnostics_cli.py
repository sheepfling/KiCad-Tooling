"""New-engineer repair guidance against real importer and policy results."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from tests.diagnostic_test_support import DiagnosticFixture
from tests.support import reference_root

pytestmark = [pytest.mark.template_checkout, pytest.mark.slow]


class DiagnosticCliTests(DiagnosticFixture):
    def test_cli_explains_import_in_text_and_json(self) -> None:
        source = self.root / "legacy"
        source.mkdir()
        project = source / "legacy.kicad_pro"
        project.write_text("{}")
        (source / "legacy.kicad_sch").write_text('(property "Sheetfile" "lost.kicad_sch")')
        command = (
            sys.executable,
            "-I",
            "-B",
            "-m",
            "kicad_tooling.template",
            "diagnose",
            "--root",
            str(reference_root()),
            "--source",
            str(project),
            "--project-id",
            "legacy-board",
            "--toolchain",
            "kicad-10.0.5",
        )
        text_log = self.root / "text-log"
        text_result = subprocess.run(
            (*command, "--log-dir", str(text_log)), capture_output=True, text=True, check=False
        )
        self.assertEqual(text_result.returncode, 1)
        self.assertIn("Fix: Find the intended sheet", text_result.stdout)
        self.assertIn(str(text_log.resolve() / "events.log"), text_result.stdout)
        self.assertIn("import-preview done", text_result.stderr)
        self.assertIn("Missing schematic sheet", (text_log / "import-preview.json").read_text())
        self.assertEqual(json.loads((text_log / "run.json").read_text())["status"], "NEEDS_WORK")
        self.assertEqual(
            json.loads((text_log / "diagnosis.json").read_text())["run_directory"],
            str(text_log.resolve()),
        )
        json_log = self.root / "json-log"
        json_result = subprocess.run(
            (*command, "--format", "json", "--log-dir", str(json_log)),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(json_result.returncode, 1)
        self.assertEqual(json.loads(json_result.stdout)["run_directory"], str(json_log.resolve()))
        full_log = self.root / "full-log"
        full_result = subprocess.run(
            (*command, "--detail", "full", "--log-dir", str(full_log)),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(full_result.returncode, 1)
        self.assertIn("[BLOCKING] IMPORT", full_result.stdout)
        self.assertEqual(
            (full_log / "diagnosis.txt").read_text().strip(), full_result.stdout.strip()
        )
        incompatible = subprocess.run(
            (*command, "--format", "json", "--detail", "full"),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(incompatible.returncode, 2)
        self.assertIn("JSON already includes every finding", incompatible.stderr)
        doctor_text = subprocess.run(
            (
                sys.executable,
                "-I",
                "-B",
                "-m",
                "kicad_tooling.template",
                "doctor",
                "--root",
                str(reference_root()),
                "--format",
                "text",
            ),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(doctor_text.returncode, 0, doctor_text.stderr)
        self.assertIn("Template doctor: PASS", doctor_text.stdout)
        unbound_bom = subprocess.run(
            (
                sys.executable,
                "-I",
                "-B",
                "-m",
                "kicad_tooling.template",
                "diagnose",
                "--project-id",
                "controller",
                "--bom",
                str(self.root / "bom.csv"),
            ),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(unbound_bom.returncode, 2)
        self.assertIn("requires --native-report", unbound_bom.stderr)
