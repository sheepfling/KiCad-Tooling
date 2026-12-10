"""Typed inputs and source-bound report for multi-snapshot offer history."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import Field, model_validator

from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .source_state_models import (
    SerializedPathDigestInventory,
    SourceInventoryFreshnessRecord,
    SourceInventoryFreshnessStatus,
    freeze_path_digest_inventory,
)
from .supplier_analysis_models import (
    SupplierAnalysisSnapshot,
    SupplierOfferCost,
    SupplierSourceComparisonBasis,
)


class SupplierTimelinePointSelection(StrictModel):
    """One explicit label and generated sourcing snapshot in caller-specified order."""

    label: Identifier
    snapshot: RepositoryPath


class SupplierTimelinePoint(StrictModel):
    """One validated dated snapshot in the timeline."""

    label: Identifier
    snapshot: SupplierAnalysisSnapshot


class SupplierOfferSeries(StrictModel):
    """Currency-scoped offer costs aligned with the explicit timeline points."""

    part_id: Identifier
    supplier: NonEmptyText
    supplier_sku: NonEmptyText
    quantity_break: int
    currency: NonEmptyText
    observations: tuple[SupplierOfferCost | None, ...]


class SupplierTimelineReport(StrictModel):
    schema_version: Literal["1", "2", "3"] = "3"
    lane: Literal["SUPPLIER_TIMELINE"] = "SUPPLIER_TIMELINE"
    build_authorized: Literal[False] = False
    purchase_authorized: Literal[False] = False
    order: Literal["INPUT_ORDER"] = "INPUT_ORDER"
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
    points: tuple[SupplierTimelinePoint, ...] = Field(min_length=3, max_length=32)
    series: tuple[SupplierOfferSeries, ...]
    unresolved_references: tuple[Identifier, ...]
    currencies: tuple[NonEmptyText, ...]
    issues: tuple[NonEmptyText, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_digest_inventories(self) -> SupplierTimelineReport:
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
    def validate_series_alignment(self) -> SupplierTimelineReport:
        if self.schema_version == "1":
            if (
                self.parts_source_freshness is not None
                or self.parts_source_comparison_basis is not None
            ):
                raise ValueError("Version 1 supplier reports cannot contain typed source freshness")
        else:
            if self.parts_source_freshness is None:
                raise ValueError("Version 2 supplier reports require typed source freshness")
            if self.parts_source_current != self.parts_source_freshness.is_current:
                raise ValueError("Supplier source-current flag must match typed source freshness")
        if self.schema_version == "3" and self.parts_source_comparison_basis is None:
            raise ValueError("Version 3 supplier timelines require a source comparison basis")
        if self.parts_source_comparison_basis is not None:
            if self.parts_source_freshness is None:
                raise ValueError("Supplier comparison basis requires typed source freshness")
            self.parts_source_comparison_basis.validate_report_freshness(
                self.parts_source_hashes,
                self.parts_input_hashes,
                self.parts_source_freshness,
            )
        labels = tuple(point.label for point in self.points)
        paths = tuple(point.snapshot.path for point in self.points)
        snapshot_ids = tuple(point.snapshot.snapshot_id for point in self.points)
        if len(set(labels)) != len(labels):
            raise ValueError("Supplier timeline labels must be unique")
        if len(set(paths)) != len(paths) or len(set(snapshot_ids)) != len(snapshot_ids):
            raise ValueError("Supplier timeline snapshots must have unique paths and IDs")
        keys: set[tuple[str, str, str, int, str]] = set()
        for item in self.series:
            key = (
                item.part_id,
                item.supplier,
                item.supplier_sku,
                item.quantity_break,
                item.currency,
            )
            if key in keys:
                raise ValueError("Supplier timeline offer series keys must be unique")
            keys.add(key)
            if len(item.observations) != len(self.points):
                raise ValueError("Every supplier offer series must align with all timeline points")
            if all(observation is None for observation in item.observations):
                raise ValueError("Supplier offer series must contain at least one observation")
            for observation in item.observations:
                if observation is None:
                    continue
                observed_key = (
                    observation.part_id,
                    observation.supplier,
                    observation.supplier_sku,
                    observation.quantity_break,
                    observation.currency,
                )
                if observed_key != key:
                    raise ValueError("Supplier offer observation differs from its series scope")
        currencies = tuple(sorted({item.currency for item in self.series}))
        if self.currencies != currencies:
            raise ValueError("Supplier timeline currencies must match its offer series")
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
