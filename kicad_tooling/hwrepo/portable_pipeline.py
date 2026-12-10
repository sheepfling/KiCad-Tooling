"""Dispatch typed requests to the portable pipeline service for each scope."""

from __future__ import annotations

from pathlib import Path
from typing import TypeAlias, assert_never, overload

from .pipeline_journal import PipelineJournal
from .project_static_pipeline import run_project_static_pipeline
from .project_static_pipeline_models import (
    ProjectStaticPipelineReport,
    ProjectStaticPipelineRequest,
)
from .repository_static_pipeline import run_repository_static_pipeline
from .static_pipeline_models import RepositoryStaticPipelineRequest, StaticPipelineReport

PortablePipelineRequest: TypeAlias = RepositoryStaticPipelineRequest | ProjectStaticPipelineRequest
PortablePipelineReport: TypeAlias = StaticPipelineReport | ProjectStaticPipelineReport


@overload
def run_portable_pipeline(
    root: Path,
    request: ProjectStaticPipelineRequest,
    journal: PipelineJournal | None = None,
) -> ProjectStaticPipelineReport: ...


@overload
def run_portable_pipeline(
    root: Path,
    request: RepositoryStaticPipelineRequest,
    journal: PipelineJournal | None = None,
) -> StaticPipelineReport: ...


@overload
def run_portable_pipeline(
    root: Path,
    request: PortablePipelineRequest,
    journal: PipelineJournal | None = None,
) -> PortablePipelineReport: ...


def run_portable_pipeline(
    root: Path,
    request: PortablePipelineRequest,
    journal: PipelineJournal | None = None,
) -> PortablePipelineReport:
    """Run the request's repository-wide or selected-project portable pipeline."""
    match request.scope:
        case "project_static":
            return run_project_static_pipeline(root, request, journal)
        case "repository_static":
            return run_repository_static_pipeline(root, request, journal)
        case _:
            assert_never(request)
