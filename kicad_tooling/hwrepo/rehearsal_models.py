"""Typed JSON contracts used by the prepared-corpus rehearsal driver."""

from __future__ import annotations

from typing import Annotated, Literal, NotRequired, TypeAlias

from pydantic import AfterValidator, JsonValue, TypeAdapter
from typing_extensions import TypedDict

from .model_primitives import (
    Digest,
    Identifier,
    NonNegativeCount,
    NonNegativeMeasure,
    PositiveCount,
    RepositoryPath,
)


def _preserve_nonblank_status(value: str) -> str:
    """Reject blank labels without normalizing an upstream tool's status."""

    if not value.strip():
        raise ValueError("observed tool status must contain a non-whitespace character")
    return value


ObservedToolStatus: TypeAlias = Annotated[str, AfterValidator(_preserve_nonblank_status)]
RehearsalStageName: TypeAlias = Literal[
    "initialize", "preview", "import", "diagnose", "verify", "native", "parts", "3d"
]
RehearsalExecutionStatus: TypeAlias = Literal["RUNNING", "RECORDED", "RUNNER_ERROR"]
RehearsalSummaryStatus: TypeAlias = Literal["RECORDED", "INCOMPLETE"]


class CorpusFixture(TypedDict):
    """One queue entry ready for a disposable project rehearsal."""

    id: Identifier
    ready: bool
    group_id: Identifier
    relative_path: RepositoryPath
    repository: str


class CorpusGroup(TypedDict):
    """Source snapshot and integrity receipt shared by queue entries."""

    id: Identifier
    inventory_path: RepositoryPath
    inventory_sha256: Digest
    source_kind: Literal["git_snapshot", "generated_actions_artifact"]
    directory: RepositoryPath
    revision: str


class CorpusInventoryItem(TypedDict):
    """One exact inventoried file or preserved symlink."""

    path: RepositoryPath
    kind: NotRequired[Literal["file", "symlink"]]
    target: NotRequired[str]
    sha256: NotRequired[Digest]


class CorpusInventory(TypedDict):
    """File inventory decoded from a prepared source snapshot."""

    files: list[CorpusInventoryItem]
    inventory_complete: NotRequired[bool]


class CorpusQueue(TypedDict):
    """Prepared fixture selection plus its source groups."""

    fixtures: list[CorpusFixture]
    groups: list[CorpusGroup]
    counts: NotRequired[JsonValue]


class ToolReport(TypedDict):
    """Projection of heterogeneous reports; preserve the open status label."""

    status: NotRequired[ObservedToolStatus]
    run_directory: NotRequired[RepositoryPath]
    findings: NotRequired[JsonValue]
    copied_sha256: NotRequired[dict[RepositoryPath, Digest]]
    directory: NotRequired[RepositoryPath]


class RehearsalStageReceipt(TypedDict):
    """One captured subprocess attempt without duplicating its full report."""

    stage: RehearsalStageName
    command: list[str]
    returncode: int
    status: ObservedToolStatus | None
    parse_error: str | None
    elapsed_seconds: NonNegativeMeasure
    run_directory: RepositoryPath | None
    findings: JsonValue


class RehearsalStage(RehearsalStageReceipt):
    """One in-memory subprocess attempt paired with its structured report."""

    report: ToolReport


class RehearsalResult(TypedDict):
    """One fixture's collected stages and integrity outcome."""

    fixture: CorpusFixture
    source_revision: str
    build_authorized: Literal[False]
    stages: list[RehearsalStage]
    status: RehearsalExecutionStatus
    copied_bytes_match: NotRequired[bool]
    error: NotRequired[str]


class RehearsalSummary(TypedDict):
    """Top-level durable summary written after the selected runs finish."""

    status: RehearsalSummaryStatus
    completed: NonNegativeCount
    selected: PositiveCount
    build_authorized: Literal[False]
    results: list[RehearsalResult]
    not_exercised: list[str]


CORPUS_QUEUE_ADAPTER = TypeAdapter(CorpusQueue)
CORPUS_INVENTORY_ADAPTER = TypeAdapter(CorpusInventory)
TOOL_REPORT_ADAPTER = TypeAdapter(ToolReport)
REHEARSAL_STAGE_RECEIPT_ADAPTER = TypeAdapter(RehearsalStageReceipt)
REHEARSAL_RESULT_ADAPTER = TypeAdapter(RehearsalResult)
REHEARSAL_SUMMARY_ADAPTER = TypeAdapter(RehearsalSummary)
