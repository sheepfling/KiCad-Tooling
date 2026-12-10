"""Typed differences between two explicitly selected parts receipts."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .comparison_change_models import Change
from .model_primitives import Digest, Identifier, RepositoryPath, StrictModel
from .purchasing_models import PurchasingReportStatus
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory

Population = Literal["FITTED", "DNP", "EXCLUDED", "UNRESOLVED"]


class BomReferenceState(StrictModel):
    part_id: str | None = None
    revision: str | None = None
    population: Population
    value: str
    footprint: str
    issue_codes: tuple[Identifier, ...] = ()


class BomReferenceDifference(StrictModel):
    reference: Identifier
    change: Change
    before: BomReferenceState | None = None
    after: BomReferenceState | None = None


class BomQuantityState(StrictModel):
    references: tuple[Identifier, ...]
    per_board: int
    required: int
    spares: int
    quantity: int


class BomQuantityDifference(StrictModel):
    part_id: Identifier
    revision: Identifier
    change: Change
    before: BomQuantityState | None = None
    after: BomQuantityState | None = None


class BomComparisonReport(StrictModel):
    schema_version: Literal["1", "2"] = "2"
    lane: Literal["BOM_COMPARISON"] = "BOM_COMPARISON"
    build_authorized: Literal[False] = False
    purchase_authorized: Literal[False] = False
    project_id: Identifier
    before_receipt: RepositoryPath
    after_receipt: RepositoryPath
    before_report_sha256: Digest
    after_report_sha256: Digest
    before_source_hashes: SerializedPathDigestInventory
    after_source_hashes: SerializedPathDigestInventory
    source_scope: Literal["SAME_PATHS", "DIFFERENT_PATHS"]
    variant_scope: Literal["NOT_RECORDED"] = "NOT_RECORDED"
    before_status: PurchasingReportStatus
    after_status: PurchasingReportStatus
    references: tuple[BomReferenceDifference, ...]
    quantities: tuple[BomQuantityDifference, ...]
    quantity_comparison_status: Literal["AVAILABLE", "INCOMPLETE_PLAN"] | None = None
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_quantity_comparison(self) -> Self:
        if self.schema_version == "1":
            if self.quantity_comparison_status is not None:
                raise ValueError("Schema-1 BOM comparisons cannot declare quantity coverage")
            return self
        if self.quantity_comparison_status is None:
            raise ValueError("Schema-2 BOM comparisons require quantity comparison status")
        if self.quantity_comparison_status == "INCOMPLETE_PLAN" and self.quantities:
            raise ValueError("Incomplete purchasing plans cannot emit grouped quantity differences")
        return self

    @model_validator(mode="after")
    def freeze_digest_inventories(self) -> Self:
        object.__setattr__(
            self, "before_source_hashes", freeze_path_digest_inventory(self.before_source_hashes)
        )
        object.__setattr__(
            self, "after_source_hashes", freeze_path_digest_inventory(self.after_source_hashes)
        )
        object.__setattr__(
            self, "artifacts_sha256", freeze_path_digest_inventory(self.artifacts_sha256)
        )
        return self
