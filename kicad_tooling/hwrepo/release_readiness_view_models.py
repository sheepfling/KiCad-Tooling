"""Saved, source-bound result of one read-only release readiness check."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from types import MappingProxyType
from typing import Annotated, Literal, TypeAlias

from pydantic import Field, PlainSerializer, model_validator

from .model_primitives import Digest, GitCommit, Identifier, RepositoryPath, StrictModel
from .release_contract_models import ReleaseApproval, ReleaseStatus
from .release_report_models import ReleaseReadinessReport
from .source_state_models import SerializedPathDigestInventory

DeclaredFileHashes: TypeAlias = Mapping[RepositoryPath, Digest | None]


def serialize_declared_file_hashes(
    value: DeclaredFileHashes,
) -> dict[RepositoryPath, Digest | None]:
    return dict(value)


SerializedDeclaredFileHashes: TypeAlias = Annotated[
    DeclaredFileHashes,
    PlainSerializer(
        serialize_declared_file_hashes,
        return_type=dict[RepositoryPath, Digest | None],
        when_used="always",
    ),
]


class ReleaseDependencyInventory(StrictModel):
    """Hash observations and independent evidence-inventory checks."""

    declared_files_sha256: SerializedDeclaredFileHashes
    artifact_enumeration_complete: bool
    evidence_references_match: bool
    report_artifact_digests_match: bool | None

    @model_validator(mode="after")
    def freeze_hashes(self) -> ReleaseDependencyInventory:
        frozen = MappingProxyType(dict(self.declared_files_sha256))
        object.__setattr__(self, "declared_files_sha256", frozen)
        return self


class ReleaseReadinessViewReport(StrictModel):
    schema_version: Literal["1", "2", "3", "4"] = "4"
    lane: Literal["RELEASE_READINESS_VIEW"] = "RELEASE_READINESS_VIEW"
    build_authorized: Literal[False] = False
    manifest: RepositoryPath
    manifest_release_id: Identifier | None = None
    manifest_sha256: Digest
    manifest_status: ReleaseStatus | None = None
    approval: ReleaseApproval | None = None
    approval_identity_authentication: Literal["NOT_PROVIDED"] = "NOT_PROVIDED"
    source_commit: GitCommit
    source_stable: bool
    dependency_inventory_complete: bool
    evidence_references_match: bool | None = None
    report_artifact_digests_match: bool | None = None
    checked_on: date
    source_hashes: SerializedPathDigestInventory
    declared_files_sha256: SerializedDeclaredFileHashes
    readiness: ReleaseReadinessReport
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_and_freeze_indexes(self) -> ReleaseReadinessViewReport:
        if self.schema_version in {"3", "4"} and self.manifest_status is None:
            raise ValueError("Release readiness view schema 3 or 4 requires manifest status")
        if self.schema_version == "4" and self.manifest_release_id is None:
            raise ValueError("Release readiness view schema 4 requires manifest release ID")
        if (
            self.manifest_release_id is not None
            and self.manifest_release_id != self.readiness.release_id
        ):
            raise ValueError("Readiness release ID must match manifest release ID")
        object.__setattr__(self, "source_hashes", MappingProxyType(dict(self.source_hashes)))
        object.__setattr__(
            self, "declared_files_sha256", MappingProxyType(dict(self.declared_files_sha256))
        )
        object.__setattr__(self, "artifacts_sha256", MappingProxyType(dict(self.artifacts_sha256)))
        return self
