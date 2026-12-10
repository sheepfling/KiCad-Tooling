"""Typed inventory for an explicitly selected project review overview."""

from __future__ import annotations

from typing import Literal, TypeAlias

from pydantic import Field, model_validator

from .catalog_source_models import CatalogSourceIdentity
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory

OverviewKind = Literal["native", "findings", "parts", "three_d", "simulation", "verification"]
Freshness = Literal["CURRENT", "STALE", "MISSING", "UNAVAILABLE", "UNKNOWN", "NOT_SELECTED"]
OverviewOutcomeText: TypeAlias = NonEmptyText


class OverviewLink(StrictModel):
    label: NonEmptyText
    path: RepositoryPath
    sha256: Digest
    receipt_bound: bool


class OverviewItem(StrictModel):
    kind: OverviewKind
    selected_path: RepositoryPath | None = None
    status: OverviewOutcomeText = "NOT_SELECTED"
    freshness: Freshness = "NOT_SELECTED"
    report_sha256: Digest | None = None
    source_commit: str | None = None
    source_hashes: SerializedPathDigestInventory = Field(default_factory=dict)
    links: tuple[OverviewLink, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def freeze_source_inventory(self) -> OverviewItem:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        return self


class ReviewOverviewReport(StrictModel):
    """A navigation snapshot; statuses remain those of their original receipts."""

    schema_version: Literal["1"] = "1"
    lane: Literal["PROJECT_REVIEW_OVERVIEW"] = "PROJECT_REVIEW_OVERVIEW"
    build_authorized: Literal[False] = False
    project_id: Identifier
    project_manifest: RepositoryPath
    project_manifest_sha256: Digest
    toolchain_id: Identifier
    kicad_version: NonEmptyText
    toolchains_catalog_source: CatalogSourceIdentity | None = None
    current_source_hashes: SerializedPathDigestInventory
    items: tuple[OverviewItem, ...]
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_report_inventories(self) -> ReviewOverviewReport:
        object.__setattr__(
            self,
            "current_source_hashes",
            freeze_path_digest_inventory(self.current_source_hashes),
        )
        object.__setattr__(
            self,
            "artifacts_sha256",
            freeze_path_digest_inventory(self.artifacts_sha256),
        )
        return self
