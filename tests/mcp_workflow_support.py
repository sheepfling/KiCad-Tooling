"""Exercise MCP workflow policy with real fixtures and explicitly synthetic native evidence."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from kicad_tooling.hwrepo.models import (
    EnvironmentCheck,
    TemplateDoctorReport,
)
from tests import test_release_evidence
from tests.contract_coach_support import create_contract_coach_workspace
from tests.support import initialize_git, reference_root


def runner_report(runner: str = "local") -> TemplateDoctorReport:
    return TemplateDoctorReport(
        native_requested=True,
        status="PASS",
        checks=(
            EnvironmentCheck(
                id="native-runner",
                required=True,
                status="PASS",
                expected="Synthetic runner",
                observed=runner,
                next_action="Synthetic test evidence only",
            ),
        ),
    )


class McpWorkflowFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="mcp-workflow-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "repository"
        shutil.copytree(reference_root(), self.root, ignore=shutil.ignore_patterns(".git", "build"))
        initialize_git(self.root)
        subprocess.run(
            (
                "git",
                "-C",
                str(self.root),
                "-c",
                "user.name=Test fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "commit",
                "-qm",
                "Synthetic fixture",
            ),
            check=True,
            capture_output=True,
        )

    def release_fixture(self):
        fixture = test_release_evidence.ReleaseEvidenceTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        return fixture

    def contract_fixture(self):
        fixture = create_contract_coach_workspace()
        self.addCleanup(fixture.cleanup)
        return fixture
