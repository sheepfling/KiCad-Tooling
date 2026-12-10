"""Comparison of two explicitly saved product BOM source revisions."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .comparison_change_models import Change
from .model_primitives import Digest, Identifier, RepositoryPath, StrictModel
from .product_models import ProductInstancePath
from .product_variant_bom_models import VariantBomInstanceState, VariantBomPartDifference
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory


class ProductRevisionSnapshot(StrictModel):
    view: RepositoryPath
    view_sha256: Digest
    product_path: RepositoryPath
    product_sha256: Digest
    parts_catalog_path: RepositoryPath | None = None
    parts_catalog_sha256: Digest | None = None
    product_revision: Identifier
    variant_id: Identifier
    variant_revision: Identifier
    source_relation: Literal["CURRENT", "HISTORICAL", "UNAVAILABLE"]
    view_status: Literal["CURRENT", "REVIEW"]
    issues: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_parts_catalog_identity(self) -> Self:
        if (self.parts_catalog_path is None) != (self.parts_catalog_sha256 is None):
            raise ValueError("Parts catalog path and digest must be present together")
        return self


class ProductRevisionInstanceDifference(StrictModel):
    path: ProductInstancePath
    change: Change
    before: VariantBomInstanceState | None = None
    after: VariantBomInstanceState | None = None


class ProductRevisionBomReport(StrictModel):
    schema_version: Literal["1"] = "1"
    lane: Literal["PRODUCT_REVISION_BOM_COMPARISON"] = "PRODUCT_REVISION_BOM_COMPARISON"
    build_authorized: Literal[False] = False
    purchase_authorized: Literal[False] = False
    product_id: Identifier
    baseline: ProductRevisionSnapshot
    candidate: ProductRevisionSnapshot
    variant_relation: Literal["SAME", "DIFFERENT"]
    product_path_relation: Literal["SAME", "DIFFERENT"]
    status: Literal["COMPARED", "REVIEW"]
    bom_projection: bool
    instances: tuple[ProductRevisionInstanceDifference, ...]
    parts: tuple[VariantBomPartDifference, ...]
    issues: tuple[str, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_projection_contract(self) -> Self:
        if self.bom_projection:
            if self.status != "COMPARED":
                raise ValueError("Canonical BOM projection requires COMPARED status")
            if self.issues:
                raise ValueError("Canonical BOM projection cannot include review issues")
            if self.baseline.view_status != "CURRENT" or self.candidate.view_status != "CURRENT":
                raise ValueError("Canonical BOM projection requires current saved views")
            if (
                self.baseline.parts_catalog_path is None
                or self.candidate.parts_catalog_path is None
            ):
                raise ValueError("Canonical BOM projection requires both saved parts catalogs")
        elif self.status != "REVIEW":
            raise ValueError("A report without canonical BOM projection must have REVIEW status")
        elif self.parts:
            raise ValueError("A REVIEW report cannot include canonical BOM part rows")
        return self

    @model_validator(mode="after")
    def freeze_artifact_digests(self) -> Self:
        object.__setattr__(
            self, "artifacts_sha256", freeze_path_digest_inventory(self.artifacts_sha256)
        )
        return self
