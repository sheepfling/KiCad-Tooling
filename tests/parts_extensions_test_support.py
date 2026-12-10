"""Actual CLI/protocol parity and authority guards for reviewed parts extensions.

Native evidence and external HTTP replies are synthetic. No supplier submission
or CAD download reaches the network, and none of these fixtures approves hardware.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pydantic import BaseModel

from kicad_tooling.hwrepo.contracts import parse_model_text, write_model
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    ProjectKind,
    PurchasingReport,
    ValidationSummary,
)
from kicad_tooling.hwrepo.parts_workflow import save_report
from kicad_tooling.hwrepo.project_configuration_sources import capture_project_configuration_by_id
from kicad_tooling.validate import hashes
from tests import test_part_picker as picker_fixture
from tests import test_parts_workflow as parts_fixture
from tests.support import reference_root

_REVIEW_URL = "https://www.digikey.com/short/abc1234"


class PartsExtensionsSupport(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="parts-extensions-")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / "repository"
        shutil.copytree(
            reference_root(),
            self.root,
            ignore=shutil.ignore_patterns(".git", "build", "__pycache__"),
        )

    def use_picker(self) -> None:
        fixture = picker_fixture.PartPickerTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root = fixture.root
        self.picker_fixture = fixture
        self.saved_native(picker_fixture.NETLIST)

    def use_order(self) -> PurchasingReport:
        fixture = parts_fixture.PartsWorkflowTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root = fixture.root
        self.parts_fixture = fixture
        report = fixture.review(boards=4, spare_percent=10, spare_minimum=3)
        self.assertEqual(report.status, "READY_FOR_ORDER_REVIEW", report.issues)
        self.assertEqual(report.native_status, "FAIL")
        save_report(Path(report.receipt_dir), report)
        self.order_path = (
            (Path(report.receipt_dir) / "report.json").relative_to(self.root).as_posix()
        )
        return report

    def saved_native(self, netlist: str) -> None:
        native = self.root / "build/native/controller"
        native.mkdir(parents=True, exist_ok=True)
        (native / "netlist.xml").write_text(netlist, encoding="utf-8")
        write_model(native / "netlist.command.json", parts_fixture.command())
        config = load_config(self.root, "examples/projects/controller/project.json")
        configuration_sources = capture_project_configuration_by_id(self.root, "controller")
        current = hashes(self.root, config.source_roots)
        write_model(
            native / "summary.json",
            ValidationSummary(
                timestamp_utc="2026-09-24T00:00:00+00:00",
                checked_commit="LOCAL_UNBOUND",
                project_id="controller",
                project_kind=ProjectKind.PCB,
                toolchains_catalog_source=configuration_sources.toolchains_catalog_source,
                checks={
                    "source_scope": CheckEvidence(status="PASS", source_hashes=current),
                    "source_unchanged": CheckEvidence(status="PASS", source_hashes=current),
                    "project_configuration_sources": CheckEvidence(
                        status="PASS",
                        files=tuple(configuration_sources.source_hashes),
                        source_hashes=configuration_sources.source_hashes,
                    ),
                    "toolchain": CheckEvidence(
                        status="PASS", observed_version=config.kicad_version, image=config.image
                    ),
                    "netlist": CheckEvidence(
                        status="FAIL", returncode=0, error="Synthetic contract mismatch"
                    ),
                },
                status="FAIL",
                artifacts_sha256={
                    "netlist.xml": digest(native / "netlist.xml"),
                    "netlist.command.json": digest(native / "netlist.command.json"),
                },
            ),
        )

    async def cli(self, model, *arguments, expected_exit=0, stub_http=False):
        command = [sys.executable, "-I", "-B", "-m", "kicad_tooling.parts"]
        if stub_http:
            # Only the external HTTP exchange is replaced. CLI parsing, persisted
            # review validation, attempt recording and response checks run normally.
            script = (
                "import runpy,sys; from unittest.mock import patch; "
                "sys.argv=['kicad_tooling.parts',*sys.argv[1:]]; "
                "p=patch('kicad_tooling.hwrepo.digikey_handoff._post',return_value="
                + repr(json.dumps(_REVIEW_URL).encode())
                + "); p.start(); runpy.run_module('kicad_tooling.parts',run_name='__main__')"
            )
            command = [sys.executable, "-B", "-c", script]
        process = await asyncio.to_thread(
            subprocess.run,
            (
                *command,
                "--root",
                str(self.root),
                "--project",
                "controller",
                *arguments,
                "--format",
                "json",
            ),
            cwd=self.base,
            env=os.environ.copy(),
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
        )
        self.assertEqual(process.returncode, expected_exit, process.stderr + process.stdout)
        return parse_model_text(process.stdout, model)

    async def call(self, client, name, model, **arguments):
        result = await client.call_tool(name, arguments)
        self.assertFalse(result.is_error, result.content)
        self.assertIsNotNone(result.structured_content)
        return model.model_validate_json(json.dumps(result.structured_content))

    @staticmethod
    def semantic(report: BaseModel, *paths: str):
        text = report.model_dump_json()
        for path in paths:
            text = text.replace(path, "<receipt>")
        return json.loads(text)

    def sources(self):
        return {
            path.relative_to(self.root).as_posix(): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file() and path.relative_to(self.root).parts[0] != "build"
        }

    def restore_sources(self, before):
        for name in self.sources().keys() - before.keys():
            (self.root / name).unlink()
        for name, content in before.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
