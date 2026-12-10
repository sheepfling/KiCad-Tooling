"""Shared disposable-project setup for verification regression suites."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from unittest.mock import patch

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.models import (
    CheckAllSummary,
    CheckEvidence,
    GovernanceLintReport,
    ProductPolicyReport,
    ProjectCheckSummary,
    RepositoryPolicyReport,
    ValidationSummary,
)
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.support import initialize_git, reference_root


def native_summary(status: Literal["PASS", "FAIL"] = "PASS") -> CheckAllSummary:
    return CheckAllSummary(
        governance=GovernanceLintReport(projects=("controller",), issues=(), status="PASS"),
        repository=RepositoryPolicyReport(status="PASS", issues=()),
        product_policy=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        projects=(
            ProjectCheckSummary(
                id="controller",
                status=status,
                summary="controller/summary.json",
                summary_sha256="a" * 64,
            ),
        ),
        status=status,
    )


def write_passing_validation_summary(
    root: Path,
    output: Path,
    configuration_sources: ProjectConfigurationSources,
) -> None:
    """Write native validation evidence bound to the selected project inputs."""
    config = configuration_sources.config
    source_hashes = hash_project_sources(root, config.source_roots)
    checks = {
        "source_scope": CheckEvidence(status="PASS", source_hashes=source_hashes),
        "source_unchanged": CheckEvidence(status="PASS", source_hashes=source_hashes),
        "toolchain": CheckEvidence(
            status="PASS",
            observed_version=config.kicad_version,
            image=config.image,
        ),
        "project_configuration_sources": CheckEvidence(
            status="PASS",
            files=tuple(configuration_sources.source_hashes),
            source_hashes=configuration_sources.source_hashes,
        ),
    }
    project_output = output / config.project_id
    project_output.mkdir(parents=True, exist_ok=True)
    write_model(
        project_output / "summary.json",
        ValidationSummary(
            timestamp_utc=datetime.now(UTC).isoformat(),
            checked_commit="LOCAL-SYNTHETIC",
            project_id=config.project_id,
            project_kind=config.kind,
            toolchains_catalog_source=configuration_sources.toolchains_catalog_source,
            checks=checks,
            status="PASS",
            artifacts_sha256={},
        ),
    )


class VerifyFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="kicad-verify-")
        self.addCleanup(temporary.cleanup)
        self.root = (Path(temporary.name) / "repository").resolve()
        create_reference_project(self.root)

    @staticmethod
    @contextmanager
    def runner_environment(local_version: str | None, docker: bool = False) -> Iterator[None]:
        with runner_environment(local_version, docker):
            yield


def create_reference_project(destination: Path) -> Path:
    """Copy and initialize the public template in a disposable test directory."""
    root = destination.resolve()
    shutil.copytree(reference_root(), root, ignore=shutil.ignore_patterns(".git"))
    initialize_git(root)
    return root


@contextmanager
def runner_environment(local_version: str | None, docker: bool = False) -> Iterator[None]:
    """Patch the tool discovery surface used by one-command verification tests."""

    def which(name: str) -> str | None:
        if name == "git":
            return "/usr/bin/git"
        if name == "docker" and docker:
            return "/usr/bin/docker"
        return None

    def output(argv: tuple[str, ...]) -> str | None:
        if "--version" in argv:
            return "git version 2.54.0"
        if "rev-parse" in argv:
            return "true"
        if "version" in argv:
            return "27.5.1"
        return None

    with (
        patch("kicad_tooling.hwrepo.doctor.shutil.which", side_effect=which),
        patch("kicad_tooling.hwrepo.doctor.command_output", side_effect=output),
        patch("kicad_tooling.hwrepo.doctor.observed_version", return_value=local_version),
    ):
        yield
