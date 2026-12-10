"""Shared vocabulary for verification-history model owners."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Field

EvidenceState = Literal["CURRENT", "STALE", "MISSING", "UNAVAILABLE", "NOT_SELECTED"]
HistoryArtifactKind: TypeAlias = Annotated[str, Field(min_length=1)]
HistorySourceCommitObservation: TypeAlias = Annotated[str, Field(min_length=1)]
CheckState = Literal["PASS", "FAIL", "NOT_RUN", "MISSING", "STALE", "UNAVAILABLE"]
StageState = Literal[
    "PASS",
    "FAIL",
    "ERROR",
    "REVIEW",
    "BLOCKED",
    "NOT_CONFIGURED",
    "NEEDS_WORK",
    "NOT_RUN",
    "MISSING",
    "STALE",
    "UNAVAILABLE",
]
StageName = Literal[
    "verification", "portable", "doctor", "native", "design_lint", "electrical", "diagnosis"
]
HistoryReleaseStatus = Literal["candidate", "approved", "NOT_SELECTED", "MISSING", "UNAVAILABLE"]
ReadinessStatus = Literal["PASS", "FAIL", "NOT_SELECTED", "MISSING", "STALE", "UNAVAILABLE"]
ReadinessComparisonKey: TypeAlias = tuple[
    ReadinessStatus,
    tuple[str, ...],
    EvidenceState,
    bool | None,
    bool | None,
    bool | None,
    bool | None,
]
