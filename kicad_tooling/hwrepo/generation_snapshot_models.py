"""Typed contracts for retained, non-authorizing project review snapshots."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, Literal, Self, TypeAlias

from pydantic import PlainSerializer, model_validator

from .model_primitives import (
    Identifier,
    NonEmptyText,
    PositiveCount,
    StrictModel,
)
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory


def serialize_snapshot_check_inventory(
    value: Mapping[Identifier, NonEmptyText],
) -> dict[Identifier, NonEmptyText]:
    return dict(value)


SnapshotCheckInventory: TypeAlias = Annotated[
    Mapping[Identifier, NonEmptyText],
    PlainSerializer(
        serialize_snapshot_check_inventory,
        return_type=dict[Identifier, NonEmptyText],
        when_used="always",
    ),
]


class SnapshotManifest(StrictModel):
    schema_version: Literal["1"] = "1"
    kind: Literal["engineering_review_snapshot"] = "engineering_review_snapshot"
    build_authorized: Literal[False] = False
    commit: NonEmptyText
    working_tree_clean: bool
    git_status: str
    python_version: NonEmptyText
    policy_version: NonEmptyText
    products: tuple[Identifier, ...]
    checks: SnapshotCheckInventory
    sources_sha256: SerializedPathDigestInventory
    artifacts_sha256: SerializedPathDigestInventory

    @model_validator(mode="after")
    def freeze_retained_indexes(self) -> Self:
        object.__setattr__(self, "checks", MappingProxyType(dict(self.checks)))
        object.__setattr__(
            self, "sources_sha256", freeze_path_digest_inventory(self.sources_sha256)
        )
        object.__setattr__(
            self,
            "artifacts_sha256",
            freeze_path_digest_inventory(self.artifacts_sha256),
        )
        return self


class SnapshotVerification(StrictModel):
    status: Literal["PASS"]
    artifacts: PositiveCount
    build_authorized: Literal[False] = False
    scope: Literal["artifact_integrity_only_not_authenticity_or_source_reconstruction"]
