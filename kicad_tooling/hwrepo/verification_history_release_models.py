"""Release and artifact records used by verification-history comparisons."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .comparison_change import change_state
from .comparison_change_models import Change
from .model_primitives import Digest, GitCommit, Identifier, RepositoryPath, StrictModel
from .release_contract_models import ReleaseApproval
from .verification_history_types import HistoryArtifactKind, HistoryReleaseStatus


class HistoryArtifact(StrictModel):
    id: Identifier
    kind: HistoryArtifactKind
    path: RepositoryPath
    sha256: Digest
    integrity: Literal["CURRENT", "STALE", "MISSING", "UNAVAILABLE"]


class HistoryRelease(StrictModel):
    manifest: RepositoryPath | None = None
    manifest_sha256: Digest | None = None
    release_id: Identifier | None = None
    source_commit: GitCommit | None = None
    source_relation: Literal["MATCHED", "MISMATCH", "UNKNOWN", "NOT_SELECTED"] = "NOT_SELECTED"
    status: HistoryReleaseStatus = "NOT_SELECTED"
    approval: ReleaseApproval | None = None
    artifacts: tuple[HistoryArtifact, ...] = ()
    issues: tuple[str, ...] = ()


class HistoryReleaseApprovalChange(StrictModel):
    status_change: Change | None = None
    approval_change: Change | None = None
    before_status: HistoryReleaseStatus
    after_status: HistoryReleaseStatus
    before_approval: ReleaseApproval | None = None
    after_approval: ReleaseApproval | None = None
    comparison_available: bool | None = None
    identity_authentication: Literal["NOT_PROVIDED"] = "NOT_PROVIDED"

    @model_validator(mode="after")
    def validate_comparison_fields(self) -> HistoryReleaseApprovalChange:
        changes = (self.status_change, self.approval_change)
        if self.comparison_available is True and any(change is None for change in changes):
            raise ValueError("Available release approval comparison requires both deltas")
        if self.comparison_available is False and any(change is not None for change in changes):
            raise ValueError("Unavailable release approval comparison cannot carry deltas")
        return self


class HistoryArtifactChange(StrictModel):
    id: Identifier
    change: Change
    before: HistoryArtifact | None = None
    after: HistoryArtifact | None = None


def release_artifact_comparison_available(
    before: HistoryRelease,
    after: HistoryRelease,
) -> bool:
    """Require a successfully read manifest on each side before deriving deltas."""
    return release_manifest_comparison_available(before, after)


def release_manifest_comparison_available(
    before: HistoryRelease,
    after: HistoryRelease,
) -> bool:
    """Require both selected manifest byte identities before comparing authored fields."""
    return all(
        item.manifest is not None and item.manifest_sha256 is not None for item in (before, after)
    )


def release_artifact_comparison_deltas(
    before: HistoryRelease,
    after: HistoryRelease,
) -> tuple[HistoryArtifactChange, ...]:
    """Compare authored artifact inventories only when both manifest bytes were read."""
    if not release_artifact_comparison_available(before, after):
        return ()
    old: dict[str, HistoryArtifact] = {item.id: item for item in before.artifacts}
    new: dict[str, HistoryArtifact] = {item.id: item for item in after.artifacts}
    changes: list[HistoryArtifactChange] = []
    for artifact_id in sorted(old.keys() | new.keys()):
        previous, current = old.get(artifact_id), new.get(artifact_id)
        changes.append(
            HistoryArtifactChange(
                id=artifact_id,
                change=change_state(previous, current),
                before=previous,
                after=current,
            )
        )
    return tuple(changes)
