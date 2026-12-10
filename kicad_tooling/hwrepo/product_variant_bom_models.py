"""Typed source-bound comparison of two authored product variant BOMs."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, TypeAlias

from pydantic import Field, model_validator

from .comparison_change_models import Change
from .model_primitives import Digest, Identifier, Reference, RepositoryPath, StrictModel
from .product_models import BomRow, ProductInstancePath
from .source_state_models import (
    SerializedPathDigestInventory,
    freeze_source_artifact_hash_indexes,
)


class VariantBomInstanceState(StrictModel):
    item: Reference
    part_id: Identifier | None = None
    revision: Identifier | None = None
    quantity: int
    population: Literal["INCLUDED", "OMITTED", "UNRESOLVED"]


class VariantBomInstanceDifference(StrictModel):
    path: ProductInstancePath
    change: Change
    before: VariantBomInstanceState
    after: VariantBomInstanceState


VariantBomInstanceIndex: TypeAlias = Mapping[ProductInstancePath, VariantBomInstanceState]


class VariantBomPartDifference(StrictModel):
    part_id: Identifier
    revision: Identifier
    change: Change
    before: BomRow | None = None
    after: BomRow | None = None


class ProductVariantBomReport(StrictModel):
    schema_version: Literal["1"] = "1"
    lane: Literal["PRODUCT_VARIANT_BOM_COMPARISON"] = "PRODUCT_VARIANT_BOM_COMPARISON"
    build_authorized: Literal[False] = False
    purchase_authorized: Literal[False] = False
    product_id: Identifier
    product_revision: Identifier
    before_variant: Identifier
    before_variant_revision: Identifier
    after_variant: Identifier
    after_variant_revision: Identifier
    product_path: RepositoryPath
    product_sha256: Digest
    source_hashes: SerializedPathDigestInventory
    before_view_sha256: Digest
    after_view_sha256: Digest
    status: Literal["CURRENT", "REVIEW"]
    bom_projection: bool
    issues: tuple[str, ...] = ()
    instances: tuple[VariantBomInstanceDifference, ...]
    parts: tuple[VariantBomPartDifference, ...]
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_hash_indexes(self) -> ProductVariantBomReport:
        return freeze_source_artifact_hash_indexes(self)
