"""Typed inputs and output for an explicitly ordered release timeline."""

from __future__ import annotations

from itertools import pairwise
from typing import Literal, Self

from pydantic import Field, model_validator

from .comparison_change import change_state
from .model_primitives import Identifier, RepositoryPath, StrictModel
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory
from .verification_history_models import (
    HistoryArtifactChange,
    HistoryCheckChange,
    HistoryEvidence,
    HistoryEvidenceChange,
    HistoryFindingChange,
    HistoryReadiness,
    HistoryReadinessChange,
    HistoryRelease,
    HistorySnapshot,
    HistorySourceChange,
    HistoryStageChange,
    StageName,
    StageState,
    readiness_issue_code_comparison_available,
    release_artifact_comparison_available,
    release_artifact_comparison_deltas,
    validate_history_evidence_and_stage_changes,
)

SourceAncestry = Literal["ANCESTOR", "NOT_ANCESTOR", "SAME", "UNKNOWN"]
MAX_TIMELINE_POINTS = 32


class TimelinePointSelection(StrictModel):
    """One explicitly chosen overview and its optional release evidence."""

    label: Identifier
    overview: RepositoryPath
    release: RepositoryPath | None = None
    readiness: RepositoryPath | None = None


class TimelineStageState(StrictModel):
    name: StageName
    status: StageState


class TimelinePoint(StrictModel):
    label: Identifier
    snapshot: HistorySnapshot
    evidence: tuple[HistoryEvidence, ...]
    stages: tuple[TimelineStageState, ...]
    release: HistoryRelease
    readiness: HistoryReadiness


class TimelineTransition(StrictModel):
    before: Identifier
    after: Identifier
    source_ancestry: SourceAncestry
    source_changes: tuple[HistorySourceChange, ...]
    evidence_changes: tuple[HistoryEvidenceChange, ...]
    check_changes: tuple[HistoryCheckChange, ...]
    stage_changes: tuple[HistoryStageChange, ...]
    finding_changes: tuple[HistoryFindingChange, ...]
    artifact_changes: tuple[HistoryArtifactChange, ...]
    readiness_change: HistoryReadinessChange
    artifact_comparison_available: bool | None = None


class VerificationTimelineReport(StrictModel):
    schema_version: Literal["1", "2", "3", "4"] = "4"
    lane: Literal["VERIFICATION_TIMELINE"] = "VERIFICATION_TIMELINE"
    build_authorized: Literal[False] = False
    order: Literal["INPUT_ORDER"] = "INPUT_ORDER"
    project_id: Identifier
    points: tuple[TimelinePoint, ...]
    transitions: tuple[TimelineTransition, ...]
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_timeline_route(self) -> Self:
        if self.schema_version not in {"2", "3", "4"}:
            return self
        labels = tuple(point.label for point in self.points)
        if not 2 <= len(labels) <= MAX_TIMELINE_POINTS:
            raise ValueError(
                f"Timeline reports must contain between 2 and {MAX_TIMELINE_POINTS} points"
            )
        if len(set(labels)) != len(labels):
            raise ValueError("Timeline point labels must be unique")
        points_by_label = {point.label: point for point in self.points}
        expected_transitions = tuple(pairwise(labels))
        actual_transitions = tuple(
            (transition.before, transition.after) for transition in self.transitions
        )
        if actual_transitions != expected_transitions:
            raise ValueError("Timeline transitions must connect adjacent points in input order")
        for transition in self.transitions:
            validate_history_evidence_and_stage_changes(
                transition.evidence_changes,
                transition.stage_changes,
            )
            if self.schema_version == "4":
                before = points_by_label[transition.before].release
                after = points_by_label[transition.after].release
                expected_available = release_artifact_comparison_available(before, after)
                if transition.artifact_comparison_available is not expected_available:
                    raise ValueError(
                        "Timeline artifact comparison availability must match the selected manifests"
                    )
                expected_artifacts = release_artifact_comparison_deltas(before, after)
                if transition.artifact_changes != expected_artifacts:
                    raise ValueError(
                        "Timeline artifact deltas must match the selected readable release manifests"
                    )
            readiness = transition.readiness_change
            before_readiness = points_by_label[transition.before].readiness
            after_readiness = points_by_label[transition.after].readiness
            if readiness.before != before_readiness or readiness.after != after_readiness:
                raise ValueError(
                    "Timeline readiness transition must match its adjacent point records"
                )
            expected = change_state(
                readiness.before.comparison_key,
                readiness.after.comparison_key,
            )
            if readiness.change != expected:
                raise ValueError(
                    "Timeline readiness change must match the retained before/after states"
                )
            if self.schema_version == "4" and readiness.comparison_available is not (
                readiness_issue_code_comparison_available(readiness.before, readiness.after)
            ):
                raise ValueError(
                    "Timeline readiness comparison availability must match the retained "
                    "receipts and evidence checks"
                )
        return self

    @model_validator(mode="after")
    def freeze_artifact_hashes(self) -> VerificationTimelineReport:
        object.__setattr__(
            self, "artifacts_sha256", freeze_path_digest_inventory(self.artifacts_sha256)
        )
        return self
