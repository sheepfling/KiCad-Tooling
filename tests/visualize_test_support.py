"""Shared synthetic project and runner setup for 3D visualization tests."""

from __future__ import annotations

import base64
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from kicad_tooling.hwrepo.models import CommandEvidence, EnvironmentCheck, TemplateDoctorReport
from tests.support import reference_root

PROJECT = "arduino-uno-status-led"
BOARD = f"examples/projects/{PROJECT}/kicad/{PROJECT}.kicad_pcb"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLttAAAAABJRU5ErkJggg=="
)
STEP = b"ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n"
GLB = (Path(__file__).parent / "fixtures" / "three_d_board.glb").read_bytes()


def passing_doctor() -> TemplateDoctorReport:
    return TemplateDoctorReport(
        native_requested=True,
        checks=(
            EnvironmentCheck(
                id="native-runner",
                required=True,
                status="PASS",
                expected="exact KiCad",
                observed="local",
                next_action="Run the selected board export.",
            ),
        ),
        status="PASS",
    )


def evidence(
    args: tuple[str, ...], *, stdout: str = "", stderr: str = "", returncode: int = 0
) -> CommandEvidence:
    return CommandEvidence(
        argv=("fake-kicad-cli", *args),
        started_utc="2026-09-24T00:00:00+00:00",
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
    )


class VisualizeTestSupport(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="visualize-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "source"
        shutil.copytree(reference_root(), self.root, ignore=shutil.ignore_patterns(".git"))
        self.board = self.root / BOARD

    def cli(self, project: str, *options: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            (
                sys.executable,
                "-I",
                "-B",
                "-m",
                "kicad_tooling.visualize",
                "--root",
                str(self.root),
                "--project",
                project,
                *options,
                "--format",
                "json",
            ),
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
