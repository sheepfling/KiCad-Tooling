"""Source identity and evidence records retained by verification history."""

from __future__ import annotations

from typing import Literal

from pydantic import TypeAdapter, ValidationError, model_validator

from .catalog_source_models import CatalogSourceIdentity
from .model_primitives import Digest, GitCommit, RepositoryPath, StrictModel
from .review_overview_models import Freshness, OverviewKind, OverviewOutcomeText
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory
from .verification_history_types import EvidenceState, HistorySourceCommitObservation


class HistorySnapshot(StrictModel):
    overview: RepositoryPath
    overview_sha256: Digest
    project_manifest_sha256: Digest
    source_hashes: SerializedPathDigestInventory
    source_fingerprint: Digest
    source_relation: Literal["CURRENT", "HISTORICAL", "UNKNOWN"]
    source_commit: HistorySourceCommitObservation | None = None
    toolchains_catalog_source: CatalogSourceIdentity | None = None
    toolchains_catalog_relation: Literal["CURRENT", "HISTORICAL", "UNKNOWN"] = "UNKNOWN"
    issues: tuple[str, ...] = ()

    @model_validator(mode="after")
    def freeze_source_inventory(self) -> HistorySnapshot:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        return self

    @property
    def git_commit_value(self) -> GitCommit | None:
        """Return a commit-shaped value while preserving other native observations."""
        if self.source_commit is None:
            return None
        try:
            adapter: TypeAdapter[GitCommit] = TypeAdapter(GitCommit)
            return adapter.validate_python(self.source_commit, strict=True)
        except ValidationError:
            return None


class HistoryEvidence(StrictModel):
    """Retain source outcome text separately from capture freshness and integrity."""

    kind: OverviewKind
    selected_path: RepositoryPath | None = None
    status: OverviewOutcomeText
    captured_freshness: Freshness
    integrity: EvidenceState
    report_sha256: Digest | None = None
    issues: tuple[str, ...] = ()
