"""Real Git/package lifecycle tests using explicitly synthetic check reports.

The hosted native lane separately prepares and restores a package from real KiCad.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.documentation import check as check_docs
from kicad_tooling.hwrepo.evidence import (
    digest,
)
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    ReleaseArtifact,
    ReleaseArtifactKind,
    ReleaseClass,
    ReleaseEvidence,
    ReleaseManifest,
    ReleaseStatus,
    ValidationSummary,
)
from kicad_tooling.hwrepo.product import check as check_product
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_id,
)
from kicad_tooling.hwrepo.project_static_pipeline_models import (
    GenerationReport,
    ProjectTestsReport,
)
from kicad_tooling.hwrepo.releasing import reference
from kicad_tooling.hwrepo.repository import check_repository
from kicad_tooling.hwrepo.static_pipeline_models import StaticPipelineReport
from kicad_tooling.lint_registry import lint
from tests.support import captured_source_state, initialize_git, reference_root


class ReleaseEvidenceFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="kicad-release-test-")
        self.addCleanup(temporary.cleanup)
        self.parent = Path(temporary.name).resolve()
        self.root = self.parent / "source"
        shutil.copytree(reference_root(), self.root, ignore=shutil.ignore_patterns(".git"))
        initialize_git(self.root)
        self.git(
            "-c",
            "user.name=Scaffold test fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "Synthetic release test source",
        )
        self.project_id = "passive-signal-reference"
        self.config = load_config(self.root, f"examples/projects/{self.project_id}/project.json")
        self.source = captured_source_state(self.root)
        self.assertTrue(self.source.clean)
        self.directory = self.root / "build/releases/test"
        self.directory.mkdir(parents=True)
        command = CommandEvidence(
            argv=("synthetic-unit-test-evidence",), started_utc="2026-01-01T00:00:00Z", returncode=0
        )
        portable = StaticPipelineReport(
            status="PASS",
            source=self.source,
            registry=lint(self.root),
            repository=check_repository(self.root),
            documentation=check_docs(self.root),
            rumdl=command,
            mdrepo=command,
            product=check_product(self.root),
            generation=GenerationReport(status="PASS", issues=()),
            ruff=command,
            pyright=command,
            unit_tests=command,
            project_tests=ProjectTestsReport(status="PASS", commands={}),
        )
        write_model(self.directory / "portable.json", portable)
        native = self.directory / "native"
        native.mkdir()
        (native / "schematic").mkdir()
        (native / "schematic/sheet.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8"
        )
        (native / "erc.json").write_text(
            json.dumps(
                {
                    "$schema": "https://schemas.kicad.org/erc.v1.json",
                    "kicad_version": "10.0.5",
                    "included_severities": ["error", "warning", "exclusion"],
                    "ignored_checks": [
                        {"key": name} for name in self.config.validation.expected_ignored_checks.erc
                    ],
                    "sheets": [{"violations": []}],
                }
            ),
            encoding="utf-8",
        )
        for name in ("version", "erc", "schematic_svg"):
            write_model(native / f"{name}.command.json", command)
        hashes = {name: self.source.files_sha256[name] for name in self.config.required_inputs}
        configuration_sources = capture_project_configuration_by_id(self.root, self.project_id)
        checks = {
            name: CheckEvidence(status="PASS")
            for name in ("governance", "repository", "product_policy", "erc", "schematic_svg")
        }
        checks.update(
            {
                "source_scope": CheckEvidence(status="PASS", source_hashes=hashes),
                "source_unchanged": CheckEvidence(status="PASS", source_hashes=hashes),
                "project_configuration_sources": CheckEvidence(
                    status="PASS",
                    files=tuple(configuration_sources.source_hashes),
                    source_hashes=configuration_sources.source_hashes,
                ),
                "toolchain": CheckEvidence(
                    status="PASS", observed_version="10.0.5", image=self.config.image
                ),
            }
        )
        self.native_path = native / "summary.json"
        write_model(
            self.native_path,
            ValidationSummary(
                timestamp_utc="2026-01-01T00:00:00Z",
                source=self.source,
                checked_commit=self.source.commit or "",
                project_id=self.project_id,
                project_kind=self.config.kind,
                assurance_profile="training",
                not_for_manufacture=True,
                checks=checks,
                status="PASS",
                artifacts_sha256={
                    path.relative_to(native).as_posix(): digest(path)
                    for path in native.rglob("*")
                    if path.is_file()
                },
            ),
        )
        review = self.directory / "review.txt"
        review.write_text(
            "Synthetic unit-test review record, not hardware approval.", encoding="utf-8"
        )
        self.manifest = ReleaseManifest(
            release_id="test",
            release_class=ReleaseClass.ENGINEERING_REVIEW,
            status=ReleaseStatus.CANDIDATE,
            source_commit=self.source.commit or "",
            toolchain_id="kicad-10.0.5",
            projects=(self.project_id,),
            libraries=(),
            interfaces=(),
            evidence=ReleaseEvidence(
                portable=reference(self.root, self.directory / "portable.json"),
                native={self.project_id: reference(self.root, self.native_path)},
            ),
            artifacts=(
                ReleaseArtifact(
                    id="review",
                    kind=ReleaseArtifactKind.REVIEW_RECORD,
                    path=review.relative_to(self.root).as_posix(),
                    sha256=digest(review),
                    intended_use="Synthetic unit-test record",
                ),
            ),
        )
        self.manifest_name = "build/releases/test/manifest.json"
        write_model(self.root / self.manifest_name, self.manifest)

    def git(self, *args: str) -> str:
        return subprocess.run(
            ("git", "-C", str(self.root), *args), check=True, capture_output=True, text=True
        ).stdout.strip()
