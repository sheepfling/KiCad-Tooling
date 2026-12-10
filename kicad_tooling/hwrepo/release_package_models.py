"""Package index and outcome contracts for portable release archives."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, GitCommit, RepositoryPath, StrictModel
from .project_configuration_identity_models import ProjectConfigurationIdentity
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory


class ReleasePackageIndex(StrictModel):
    schema_version: Literal["1", "2", "3"] = "1"
    source_commit: GitCommit
    manifest: RepositoryPath
    files_sha256: SerializedPathDigestInventory
    project_configuration_identities: tuple[ProjectConfigurationIdentity, ...] = ()
    source_stable: bool | None = None
    artifact_enumeration_complete: bool | None = None
    evidence_references_match: bool | None = None
    report_artifact_digests_match: bool | None = None

    @model_validator(mode="after")
    def freeze_file_hashes(self) -> ReleasePackageIndex:
        object.__setattr__(self, "files_sha256", freeze_path_digest_inventory(self.files_sha256))
        project_ids = tuple(item.project_id for item in self.project_configuration_identities)
        if len(project_ids) != len(set(project_ids)):
            raise ValueError("Release package cannot repeat project configuration identities")
        if self.schema_version in {"2", "3"} and not project_ids:
            raise ValueError(
                f"Release package schema {self.schema_version} requires project configuration identities"
            )
        if self.schema_version == "3" and any(
            value is not True
            for value in (
                self.source_stable,
                self.artifact_enumeration_complete,
                self.evidence_references_match,
                self.report_artifact_digests_match,
            )
        ):
            raise ValueError("Release package schema 3 requires verified artifact inventory flags")
        return self


class ReleasePackageReport(StrictModel):
    status: Literal["PASS", "FAIL"]
    source_commit: GitCommit
    package: str
    package_sha256: Digest
    manifest: RepositoryPath
    restored_to: str | None = None
    build_authorized: Literal[False] = False
    source_stable: bool | None = None
    artifact_enumeration_complete: bool | None = None
    evidence_references_match: bool | None = None
    report_artifact_digests_match: bool | None = None
