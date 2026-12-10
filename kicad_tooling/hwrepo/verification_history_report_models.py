"""Validated aggregate report for comparing two verification-history snapshots."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .comparison_change import change_state
from .model_primitives import Identifier, StrictModel
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory
from .verification_history_change_models import (
    HistoryCheckChange,
    HistoryEvidenceChange,
    HistoryFindingChange,
    HistorySourceChange,
    HistoryStageChange,
    HistoryToolchainCatalogChange,
    validate_history_evidence_and_stage_changes,
)
from .verification_history_identity_models import HistorySnapshot
from .verification_history_readiness_models import (
    HistoryReadinessChange,
    readiness_issue_code_comparison_available,
)
from .verification_history_release_models import (
    HistoryArtifactChange,
    HistoryRelease,
    HistoryReleaseApprovalChange,
    release_artifact_comparison_available,
    release_artifact_comparison_deltas,
    release_manifest_comparison_available,
)


class VerificationHistoryReport(StrictModel):
    schema_version: Literal["1", "2", "3", "4", "5", "6"] = "6"
    lane: Literal["VERIFICATION_HISTORY"] = "VERIFICATION_HISTORY"
    build_authorized: Literal[False] = False
    project_id: Identifier
    baseline: HistorySnapshot
    candidate: HistorySnapshot
    baseline_release: HistoryRelease
    candidate_release: HistoryRelease
    release_approval_change: HistoryReleaseApprovalChange | None = None
    source_changes: tuple[HistorySourceChange, ...]
    toolchains_catalog_change: HistoryToolchainCatalogChange = Field(
        default_factory=HistoryToolchainCatalogChange
    )
    evidence_changes: tuple[HistoryEvidenceChange, ...]
    check_changes: tuple[HistoryCheckChange, ...]
    stage_changes: tuple[HistoryStageChange, ...] = ()
    finding_changes: tuple[HistoryFindingChange, ...]
    artifact_changes: tuple[HistoryArtifactChange, ...]
    artifact_comparison_available: bool | None = None
    readiness_change: HistoryReadinessChange
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_source_change_inventory(self) -> VerificationHistoryReport:
        if self.schema_version not in {"5", "6"}:
            return self
        changes_by_path = {item.path: item for item in self.source_changes}
        if len(changes_by_path) != len(self.source_changes):
            raise ValueError("Source change inventory cannot contain duplicate paths")
        expected_paths = self.baseline.source_hashes.keys() | self.candidate.source_hashes.keys()
        if changes_by_path.keys() != expected_paths:
            raise ValueError("Source change inventory must cover both retained source inventories")
        for path, item in changes_by_path.items():
            before_sha256 = self.baseline.source_hashes.get(path)
            after_sha256 = self.candidate.source_hashes.get(path)
            if item.before_sha256 != before_sha256 or item.after_sha256 != after_sha256:
                raise ValueError("Source change hashes must match the retained source inventories")
            if item.change != change_state(before_sha256, after_sha256):
                raise ValueError("Source change labels must match the retained source hashes")
        return self

    @model_validator(mode="after")
    def validate_evidence_and_stage_change_labels(self) -> VerificationHistoryReport:
        if self.schema_version not in {"5", "6"}:
            return self
        validate_history_evidence_and_stage_changes(self.evidence_changes, self.stage_changes)
        return self

    @model_validator(mode="after")
    def require_release_approval_change_in_versioned_schema(self) -> VerificationHistoryReport:
        if self.schema_version in {"3", "4", "5", "6"} and self.release_approval_change is None:
            raise ValueError(
                "Verification history schema 3, 4, or 5 requires release approval comparison"
            )
        return self

    @model_validator(mode="after")
    def validate_artifact_comparison(self) -> VerificationHistoryReport:
        if self.schema_version not in {"4", "5", "6"}:
            if self.artifact_comparison_available is not None:
                raise ValueError("Artifact comparison availability requires history schema 4 or 5")
            return self
        expected_available = release_artifact_comparison_available(
            self.baseline_release, self.candidate_release
        )
        if self.artifact_comparison_available is not expected_available:
            raise ValueError(
                "Schema 4, 5, or 6 artifact comparison availability must match readable selected manifests"
            )
        expected_changes = release_artifact_comparison_deltas(
            self.baseline_release, self.candidate_release
        )
        if self.artifact_changes != expected_changes:
            raise ValueError("Artifact deltas must match the selected readable release manifests")
        return self

    @model_validator(mode="after")
    def validate_release_approval_comparison(self) -> VerificationHistoryReport:
        if self.schema_version not in {"5", "6"}:
            return self
        comparison = self.release_approval_change
        if comparison is None:
            raise ValueError("Schema 5 or 6 requires a release approval comparison record")
        expected_available = release_manifest_comparison_available(
            self.baseline_release, self.candidate_release
        )
        if comparison.comparison_available is not expected_available:
            raise ValueError(
                "Schema 5 or 6 release approval comparison availability must match readable manifests"
            )
        if (
            comparison.before_status != self.baseline_release.status
            or comparison.after_status != self.candidate_release.status
            or comparison.before_approval != self.baseline_release.approval
            or comparison.after_approval != self.candidate_release.approval
        ):
            raise ValueError("Release approval comparison must retain the selected manifest values")
        if expected_available and (
            comparison.status_change
            != change_state(self.baseline_release.status, self.candidate_release.status)
            or comparison.approval_change
            != change_state(self.baseline_release.approval, self.candidate_release.approval)
        ):
            raise ValueError("Release approval deltas must match the selected readable manifests")
        return self

    @model_validator(mode="after")
    def validate_readiness_change(self) -> VerificationHistoryReport:
        if self.schema_version not in {"5", "6"}:
            return self
        expected_available = readiness_issue_code_comparison_available(
            self.readiness_change.before,
            self.readiness_change.after,
        )
        if self.readiness_change.comparison_available is not expected_available:
            raise ValueError(
                "Readiness issue-code comparison availability must match the retained "
                "receipts and evidence checks"
            )
        expected = change_state(
            self.readiness_change.before.comparison_key,
            self.readiness_change.after.comparison_key,
        )
        if self.readiness_change.change != expected:
            raise ValueError(
                "Readiness change must match the retained before/after readiness states"
            )
        return self

    @model_validator(mode="after")
    def freeze_artifact_inventory(self) -> VerificationHistoryReport:
        object.__setattr__(
            self,
            "artifacts_sha256",
            freeze_path_digest_inventory(self.artifacts_sha256),
        )
        return self
