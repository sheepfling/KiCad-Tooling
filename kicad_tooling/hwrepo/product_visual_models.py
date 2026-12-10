"""Typed source-bound product hierarchy and relation review records."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .model_primitives import Digest, Identifier, RepositoryPath, StrictModel
from .product_harness_observation_models import (
    ProductHarnessEndpointObservation,
    ProductHarnessProjectEvidence,
)
from .product_models import HarnessScheduleRow, ProductInstancePath
from .source_state_models import (
    SerializedPathDigestInventory,
    freeze_path_digest_inventory,
    freeze_source_artifact_hash_indexes,
)


class ProductVisualInstance(StrictModel):
    path: ProductInstancePath
    parent: ProductInstancePath | None = None
    item: str
    quantity: int
    kind: Literal["BUILT", "PHANTOM", "PURCHASED", "PART", "UNRESOLVED"]
    population: Literal["INCLUDED", "OMITTED"]
    project_id: Identifier | None = None


class ProductVisualEndpoint(StrictModel):
    terminal_id: Identifier
    instance: str | None = None
    pin: str | None = None
    interface_id: Identifier | None = None
    interface_pin: str | None = None
    status: Literal["RESOLVED", "MISSING", "OMITTED"]


class ProductVisualRelation(StrictModel):
    id: Identifier
    kind: Literal["electrical", "functional", "mechanical", "protocol"]
    from_endpoint: ProductVisualEndpoint
    to_endpoint: ProductVisualEndpoint
    harness: Identifier | None = None
    assurance: str
    evidence: tuple[Identifier, ...] = ()
    population: Literal["INCLUDED", "OMITTED", "UNRESOLVED"]
    origin: Literal["AUTHORED"] = "AUTHORED"


class ProductProjectIdentity(StrictModel):
    project_id: Identifier
    config_path: RepositoryPath | None = None
    config_sha256: Digest | None = None
    source_hashes: SerializedPathDigestInventory = Field(default_factory=dict)
    status: Literal["CURRENT", "MISSING", "UNAVAILABLE"]
    issue: str | None = None

    @model_validator(mode="after")
    def freeze_source_hashes(self) -> ProductProjectIdentity:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        return self


class ProductVisualReport(StrictModel):
    """Authored product relationships, never observed wiring or build approval."""

    schema_version: Literal["1"] = "1"
    lane: Literal["PRODUCT_VISUAL_REVIEW"] = "PRODUCT_VISUAL_REVIEW"
    build_authorized: Literal[False] = False
    observed_wiring: Literal[False] = False
    product_id: Identifier
    product_revision: Identifier
    variant_id: Identifier
    variant_revision: Identifier
    status: Literal["CURRENT", "REVIEW"]
    product_path: RepositoryPath
    product_sha256: Digest
    parts_catalog_path: RepositoryPath | None = None
    parts_catalog_sha256: Digest | None = None
    source_hashes: SerializedPathDigestInventory
    projects: tuple[ProductProjectIdentity, ...]
    harness_board_evidence: tuple[ProductHarnessProjectEvidence, ...] = ()
    harness_endpoint_observations: tuple[ProductHarnessEndpointObservation, ...] = ()
    observation_status: Literal["NOT_REQUESTED", "CURRENT", "REVIEW"] = "NOT_REQUESTED"
    observed_board_endpoints: bool = False
    instances: tuple[ProductVisualInstance, ...]
    relations: tuple[ProductVisualRelation, ...]
    harnesses: tuple[HarnessScheduleRow, ...] = ()
    system_projection: bool
    harness_projection: bool
    open_items: tuple[str, ...] = ()
    issues: tuple[str, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_hash_indexes(self) -> ProductVisualReport:
        return freeze_source_artifact_hash_indexes(self)
