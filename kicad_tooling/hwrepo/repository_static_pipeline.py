"""Repository-wide portable checks and their typed report assembly."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from .. import package_version
from .command_evidence_models import CommandEvidence
from .documentation import check as documentation_check
from .evidence import capture_source_state
from .governance_lint import lint
from .pipeline_journal import PipelineJournal
from .product import check as product_check
from .project_static_pipeline import checked_project_tests, generation_report
from .repository import check_repository
from .source_state_models import (
    SourceStateCaptureComparison,
    SourceStateCaptureComparisonStatus,
)
from .static_pipeline_models import RepositoryStaticPipelineRequest, StaticPipelineReport

_Result = TypeVar("_Result", bound=BaseModel)


def phase(journal: PipelineJournal | None, name: str, action: Callable[[], _Result]) -> _Result:
    return action() if journal is None else journal.stage(name, action)


def run_command(root: Path, *argv: str) -> CommandEvidence:
    """Execute one quality tool and preserve its typed outcome in the report."""
    started = datetime.now(UTC).isoformat()
    try:
        result = subprocess.run(
            argv,
            cwd=root,
            text=True,
            capture_output=True,
            check=False,
        )
        return CommandEvidence(
            argv=argv,
            started_utc=started,
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )
    except OSError as exc:
        return CommandEvidence(
            argv=argv,
            started_utc=started,
            returncode=127,
            error=str(exc),
        )


def run_repository_static_pipeline(
    root: Path,
    request: RepositoryStaticPipelineRequest,
    journal: PipelineJournal | None = None,
) -> StaticPipelineReport:
    """Run the full repository policy checks and verify source stability."""
    before = phase(journal, "source-before", lambda: capture_source_state(root))
    registry = phase(journal, "registry", lambda: lint(root))
    repository = phase(journal, "repository", lambda: check_repository(root))
    documentation = phase(journal, "documentation", lambda: documentation_check(root))
    rumdl = phase(
        journal,
        "rumdl",
        lambda: run_command(
            root,
            sys.executable,
            "-I",
            "-X",
            "utf8",
            "-m",
            "kicad_tooling.markdown_check",
            "check",
            ".",
            "--no-cache",
        ),
    )
    mdrepo = phase(
        journal,
        "mdrepo",
        lambda: run_command(root, sys.executable, "-I", "-m", "mdrepo", "check", "."),
    )
    product = phase(journal, "product", lambda: product_check(root))
    generation = phase(journal, "generation", lambda: generation_report(root))
    project_tests = phase(
        journal,
        "project-tests",
        lambda: checked_project_tests(root, workers=request.workers),
    )
    after = phase(journal, "source-after", lambda: capture_source_state(root))
    source_capture = phase(
        journal,
        "source-comparison",
        lambda: SourceStateCaptureComparison.from_results(before, after),
    )
    passed = (
        registry.status == "PASS"
        and repository.status == "PASS"
        and documentation.status == "PASS"
        and rumdl.returncode == 0
        and mdrepo.returncode == 0
        and product.status == "PASS"
        and generation.status == "PASS"
        and project_tests.status == "PASS"
        and source_capture.status == SourceStateCaptureComparisonStatus.STABLE
    )
    source = before.source
    if source is not None and source_capture.status != SourceStateCaptureComparisonStatus.STABLE:
        source = source.model_copy(update={"clean": False})
    return StaticPipelineReport(
        status="PASS" if passed else "FAIL",
        source=source,
        source_capture=source_capture,
        registry=registry,
        repository=repository,
        documentation=documentation,
        rumdl=rumdl,
        mdrepo=mdrepo,
        product=product,
        generation=generation,
        scope="repository_static",
        tooling_version=package_version(),
        project_tests=project_tests,
    )
