"""Typed, currency-separated comparison of dated saved supplier offers."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from .model_primitives import (
    Digest,
    GitCommit,
    Identifier,
    NonEmptyText,
    RepositoryPath,
    StrictModel,
)
from .source_state_models import (
    SerializedPathDigestInventory,
    SourceHashComparisonMode,
    SourceInventoryComparisonBasis,
    SourceInventoryFreshnessRecord,
    SourceInventoryFreshnessStatus,
    freeze_path_digest_inventory,
)

OfferFreshness = Literal["CURRENT", "STALE", "FUTURE"]
OfferChange = Literal[
    "ADDED",
    "REMOVED",
    "CHANGED",
    "UNCHANGED",
    "NOT_RECORDED_BEFORE",
    "NOT_RECORDED_AFTER",
]


class SupplierSourceComparisonBasis(StrictModel):
    """Current project identity and exact path observations behind supplier freshness."""

    current_project_manifest_sha256: Digest
    current_project_source_hashes: SerializedPathDigestInventory
    comparison: SourceInventoryComparisonBasis

    @model_validator(mode="after")
    def freeze_current_source_hashes(self) -> SupplierSourceComparisonBasis:
        object.__setattr__(
            self,
            "current_project_source_hashes",
            freeze_path_digest_inventory(self.current_project_source_hashes),
        )
        if self.comparison.mode is not SourceHashComparisonMode.EXPECTED_PATHS:
            raise ValueError("Supplier freshness requires an expected-path comparison")
        if any(
            self.comparison.observed_hashes.get(path) != checksum
            for path, checksum in self.current_project_source_hashes.items()
            if path in self.comparison.expected_hashes
        ):
            raise ValueError(
                "Supplier observed hashes must match the retained current project source inventory"
            )
        return self

    def validate_report_freshness(
        self,
        source_hashes: SerializedPathDigestInventory,
        input_hashes: SerializedPathDigestInventory,
        freshness: SourceInventoryFreshnessRecord,
    ) -> None:
        """Bind the replayable comparison to the original parts receipt and result."""
        expected = {**source_hashes, **input_hashes}
        if dict(self.comparison.expected_hashes) != expected:
            raise ValueError(
                "Supplier freshness basis must compare the selected parts source and input hashes"
            )
        if self.comparison.freshness_record() != freshness:
            raise ValueError(
                "Supplier freshness result must replay from its retained comparison basis"
            )


class SupplierAnalysisSnapshot(StrictModel):
    snapshot_id: Identifier
    path: RepositoryPath
    sha256: Digest
    source_commit: GitCommit
    observed_at: AwareDatetime
    freshness: OfferFreshness
    validation_status: Literal["PASS", "FAIL"]
    validation_issues: tuple[NonEmptyText, ...] = ()


class SupplierOfferCost(StrictModel):
    offer_id: Identifier
    part_id: Identifier
    supplier: NonEmptyText
    supplier_sku: NonEmptyText
    region: NonEmptyText
    source_url: NonEmptyText
    currency: NonEmptyText
    quantity_break: int
    unit_price_minor: int | None = None
    availability: NonEmptyText
    lead_time_days: int | None = None
    minimum_order_quantity: int | None = None
    package_multiple: int | None = None
    requested_quantity: int | None = None
    order_quantity: int | None = None
    extended_minor: int | None = None
    status: Literal[
        "QUOTED",
        "MISSING_PRICE",
        "PACKAGING_UNKNOWN",
        "BREAK_NOT_MET",
        "NOT_IN_BOM",
        "REVISION_AMBIGUOUS",
    ]


class SupplierOfferDifference(StrictModel):
    part_id: Identifier
    supplier: NonEmptyText
    supplier_sku: NonEmptyText
    quantity_break: int
    change: OfferChange
    before: SupplierOfferCost | None = None
    after: SupplierOfferCost | None = None


class SupplierAnalysisReport(StrictModel):
    schema_version: Literal["1", "2", "3", "4"] = "4"
    lane: Literal["SUPPLIER_ANALYSIS"] = "SUPPLIER_ANALYSIS"
    build_authorized: Literal[False] = False
    purchase_authorized: Literal[False] = False
    project_id: Identifier
    parts_receipt: RepositoryPath
    parts_receipt_sha256: Digest
    parts_source_hashes: SerializedPathDigestInventory
    parts_input_hashes: SerializedPathDigestInventory
    parts_source_current: bool
    parts_source_freshness: SourceInventoryFreshnessRecord | None = None
    parts_source_comparison_basis: SupplierSourceComparisonBasis | None = None
    as_of: date
    max_age_days: int = Field(ge=0)
    before: SupplierAnalysisSnapshot
    after: SupplierAnalysisSnapshot
    offers: tuple[SupplierOfferDifference, ...]
    unresolved_references: tuple[Identifier, ...]
    currencies: tuple[NonEmptyText, ...]
    issues: tuple[NonEmptyText, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_digest_inventories(self) -> SupplierAnalysisReport:
        """Detach source, input, and output hashes from mutable caller maps."""
        for field_name in (
            "parts_source_hashes",
            "parts_input_hashes",
            "artifacts_sha256",
        ):
            object.__setattr__(
                self,
                field_name,
                freeze_path_digest_inventory(getattr(self, field_name)),
            )
        return self

    @model_validator(mode="after")
    def validate_report_contract(self) -> SupplierAnalysisReport:
        if self.schema_version == "1":
            if (
                self.parts_source_freshness is not None
                or self.parts_source_comparison_basis is not None
            ):
                raise ValueError("Version 1 supplier reports cannot contain typed source freshness")
        elif self.parts_source_freshness is None:
            raise ValueError("Version 2, 3, and 4 supplier reports require typed source freshness")
        elif self.parts_source_current != self.parts_source_freshness.is_current:
            raise ValueError("Supplier source-current flag must match typed source freshness")
        if self.schema_version == "4" and self.parts_source_comparison_basis is None:
            raise ValueError("Version 4 supplier reports require a source comparison basis")
        if self.parts_source_comparison_basis is not None:
            if self.parts_source_freshness is None:
                raise ValueError("Supplier comparison basis requires typed source freshness")
            self.parts_source_comparison_basis.validate_report_freshness(
                self.parts_source_hashes,
                self.parts_input_hashes,
                self.parts_source_freshness,
            )

        if self.schema_version in {"1", "2"}:
            if any(
                item.change in {"NOT_RECORDED_BEFORE", "NOT_RECORDED_AFTER"} for item in self.offers
            ):
                raise ValueError(
                    "Legacy supplier reports cannot contain version 3 comparison states"
                )
            return self

        for item in self.offers:
            if item.before is None and item.after is not None:
                expected: OfferChange = "NOT_RECORDED_BEFORE"
            elif item.before is not None and item.after is None:
                expected = "NOT_RECORDED_AFTER"
            elif item.before is not None and item.after is not None:
                expected = "UNCHANGED" if item.before == item.after else "CHANGED"
            else:
                raise ValueError("Version 3 supplier rows need at least one recorded offer")
            if item.change != expected:
                raise ValueError(
                    "Version 3 supplier comparison state must match the recorded offer sides"
                )
        return self

    @property
    def parts_source_freshness_status(self) -> SourceInventoryFreshnessStatus:
        """Return typed state, projecting legacy version 1 receipts as current or stale."""
        if self.parts_source_freshness is not None:
            return self.parts_source_freshness.status
        return (
            SourceInventoryFreshnessStatus.CURRENT
            if self.parts_source_current
            else SourceInventoryFreshnessStatus.STALE
        )
