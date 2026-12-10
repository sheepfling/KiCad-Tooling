"""Typed review of one authored return net against retained native observations."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    RepositoryPath,
    StrictModel,
)
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory


class GroundingPinView(StrictModel):
    pin: Reference
    expected_net: NetName | None = None
    observed_nets: tuple[NetName, ...] = ()
    status: Literal[
        "MATCH", "DIFFERENT", "MISSING", "UNCONNECTED", "AMBIGUOUS", "UNDECLARED", "UNREVIEWED"
    ]


class GroundingViewReport(StrictModel):
    schema_version: Literal["1"] = "1"
    lane: Literal["GROUNDING_VIEW"] = "GROUNDING_VIEW"
    build_authorized: Literal[False] = False
    project_id: Identifier
    net: NetName
    basis: NonEmptyText
    source_receipt: RepositoryPath
    source_report_sha256: Digest
    requirements_sha256: Digest
    observed_sha256: Digest | None = None
    observation_status: Literal["RETAINED", "UNREVIEWED"]
    source_status: Literal["CURRENT", "STALE", "UNKNOWN", "UNAVAILABLE"] = "UNKNOWN"
    pins: tuple[GroundingPinView, ...]
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_artifact_inventory(self) -> Self:
        object.__setattr__(
            self, "artifacts_sha256", freeze_path_digest_inventory(self.artifacts_sha256)
        )
        return self
