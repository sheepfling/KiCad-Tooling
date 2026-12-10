"""Typed comparison of two retained native board-variant populations."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .comparison_change_models import Change
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory


class BoardVariantState(StrictModel):
    schematic: Literal["FITTED", "DNP", "ABSENT"]
    board: Literal["FITTED", "DNP", "ABSENT"]
    part_id: str | None = None
    value: str | None = None
    footprint: str | None = None


class BoardVariantReferenceChange(StrictModel):
    reference: NonEmptyText
    change: Change
    before: BoardVariantState | None = None
    after: BoardVariantState | None = None


class BoardVariantQuantityChange(StrictModel):
    part_id: Identifier
    value: str
    footprint: str
    change: Change
    before: int
    after: int
    before_references: tuple[NonEmptyText, ...] = ()
    after_references: tuple[NonEmptyText, ...] = ()


class BoardVariantSide(StrictModel):
    name: str
    evidence_sha256: SerializedPathDigestInventory
    unresolved_fitted: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def freeze_evidence_hashes(self) -> BoardVariantSide:
        object.__setattr__(
            self, "evidence_sha256", freeze_path_digest_inventory(self.evidence_sha256)
        )
        return self


class BoardVariantComparisonReport(StrictModel):
    """One source snapshot and two explicit named KiCad variant observations."""

    schema_version: Literal["1", "2"] = "2"
    lane: Literal["BOARD_VARIANT_COMPARISON"] = "BOARD_VARIANT_COMPARISON"
    build_authorized: Literal[False] = False
    purchase_authorized: Literal[False] = False
    project_id: Identifier
    findings_view: RepositoryPath
    findings_view_sha256: Digest
    lint_report: RepositoryPath
    lint_report_sha256: Digest
    source_hashes: SerializedPathDigestInventory
    before: BoardVariantSide
    after: BoardVariantSide
    references: tuple[BoardVariantReferenceChange, ...]
    quantities: tuple[BoardVariantQuantityChange, ...]
    quantity_scope: Literal["ALL_FITTED_REFERENCES", "IDENTIFIED_REFERENCES_ONLY"] | None = None
    issues: tuple[str, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_quantity_scope(self) -> Self:
        if self.schema_version == "1":
            if self.quantity_scope is not None:
                raise ValueError("Schema-1 board variant comparisons cannot declare quantity scope")
            return self
        if self.quantity_scope is None:
            raise ValueError("Schema-2 board variant comparisons require quantity scope")
        has_unresolved = bool(self.before.unresolved_fitted or self.after.unresolved_fitted)
        expected = "IDENTIFIED_REFERENCES_ONLY" if has_unresolved else "ALL_FITTED_REFERENCES"
        if self.quantity_scope != expected:
            raise ValueError("Board variant quantity scope differs from unresolved references")
        before_references = tuple(
            reference.casefold()
            for quantity in self.quantities
            for reference in quantity.before_references
        )
        after_references = tuple(
            reference.casefold()
            for quantity in self.quantities
            for reference in quantity.after_references
        )
        if any(
            quantity.before != len(quantity.before_references)
            or quantity.after != len(quantity.after_references)
            for quantity in self.quantities
        ):
            raise ValueError("Board variant quantity counts must match their reference lists")
        if len(before_references) != len(set(before_references)) or len(after_references) != len(
            set(after_references)
        ):
            raise ValueError("Board variant grouped quantity references must be unique per side")
        if set(before_references) & {
            reference.casefold() for reference in self.before.unresolved_fitted
        } or set(after_references) & {
            reference.casefold() for reference in self.after.unresolved_fitted
        }:
            raise ValueError("Unresolved fitted references cannot appear in grouped quantities")
        return self

    @model_validator(mode="after")
    def freeze_hash_inventories(self) -> BoardVariantComparisonReport:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        object.__setattr__(
            self, "artifacts_sha256", freeze_path_digest_inventory(self.artifacts_sha256)
        )
        return self
