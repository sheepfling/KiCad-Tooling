"""Source-bound contracts for automatic footprint-model assignment."""

from __future__ import annotations

from typing import Literal

from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .source_state_models import (
    SerializedPathDigestInventory,
    SerializedSourcePreconditionInventory,
    SourceIndexPlan,
)


class AutoCadItem(StrictModel):
    reference: NonEmptyText
    footprint: str
    status: Literal["READY", "ALREADY_PRESENT", "NEEDS_REVIEW"]
    detail: NonEmptyText


class AutoCadPlan(SourceIndexPlan):
    schema_version: Literal["1"] = "1"
    project_id: Identifier
    preconditions: SerializedSourcePreconditionInventory
    after_hashes: SerializedPathDigestInventory


class AutoCadAsset(StrictModel):
    source: NonEmptyText
    sha256: Digest
    destination: RepositoryPath


class AutoCadProvenance(StrictModel):
    schema_version: Literal["1"] = "1"
    footprint: NonEmptyText
    source: NonEmptyText
    source_sha256: Digest
    models: tuple[AutoCadAsset, ...]
    alignment_basis: Literal["matching_pad_geometry_and_authored_model_transforms"] = (
        "matching_pad_geometry_and_authored_model_transforms"
    )
    physical_fit_verified: Literal[False] = False


class AutoCadReport(StrictModel):
    schema_version: Literal["1"] = "1"
    project_id: Identifier
    status: Literal["PLAN", "APPLIED", "NEEDS_REVIEW", "BLOCKED"]
    items: tuple[AutoCadItem, ...] = ()
    files: tuple[RepositoryPath, ...] = ()
    issues: tuple[str, ...] = ()
    plan_path: str | None = None
    receipt_directory: str
    diff: str = ""
    build_authorized: Literal[False] = False
