"""Source-bound plan and receipt contracts for explicit supplier handoffs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Literal, Self

from pydantic import StringConstraints, model_validator

from .digikey_handoff_models import DigiKeyHandoffPayload
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .purchasing_models import PurchasingReport
from .source_state_models import (
    SerializedPathDigestInventory,
    SerializedSourcePreconditionInventory,
    freeze_path_digest_inventory,
    freeze_source_precondition_inventory,
)


@dataclass(frozen=True, slots=True)
class SupplierPartsReviewCapture:
    """Selected parts-review path, validated report, and digest of its exact bytes."""

    source_path: RepositoryPath
    report: PurchasingReport
    sha256: Digest


class SupplierHandoffPlan(StrictModel):
    """Reviewed, source-bound BOM payload for one explicit supplier submission."""

    schema_version: Literal["1"] = "1"
    supplier: Literal["digikey"] = "digikey"
    project_id: Identifier
    parts_report: RepositoryPath
    report_sha256: Digest
    payload: DigiKeyHandoffPayload
    payload_sha256: Digest
    source_hashes: SerializedPathDigestInventory
    preconditions: SerializedSourcePreconditionInventory
    purchase_authorized: Literal[False] = False
    build_authorized: Literal[False] = False

    @model_validator(mode="after")
    def freeze_source_indexes(self) -> Self:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        object.__setattr__(
            self,
            "preconditions",
            freeze_source_precondition_inventory(self.preconditions),
        )
        return self


class SupplierHandoffReport(StrictModel):
    schema_version: Literal["1"] = "1"
    status: Literal["PREPARED", "SENT", "UNCERTAIN", "BLOCKED"]
    project_id: Identifier
    supplier: Literal["digikey"] = "digikey"
    handoff: RepositoryPath
    handoff_sha256: Digest
    payload_sha256: Digest
    attempt_receipt: RepositoryPath | None = None
    single_use_url: (
        Annotated[
            str,
            StringConstraints(pattern=r"^https://www\.digikey\.com/short/[a-z0-9]{7,8}$"),
        ]
        | None
    ) = None
    issues: tuple[NonEmptyText, ...] = ()
    purchase_authorized: Literal[False] = False
    build_authorized: Literal[False] = False

    @model_validator(mode="after")
    def validate_outcome_evidence(self) -> Self:
        has_attempt = self.attempt_receipt is not None
        has_url = self.single_use_url is not None
        has_issues = bool(self.issues)
        if self.status == "PREPARED":
            if has_attempt or has_url or has_issues:
                raise ValueError("Prepared handoffs cannot carry submission outcome evidence")
        elif self.status == "SENT":
            if not has_attempt or not has_url or has_issues:
                raise ValueError("Sent handoffs require an attempt receipt and supplier URL only")
        elif self.status == "UNCERTAIN":
            if not has_attempt or has_url or not has_issues:
                raise ValueError("Uncertain handoffs require an attempt receipt and issue detail")
        elif not has_attempt or not has_issues:
            raise ValueError("Blocked handoffs require an attempt receipt and issue detail")
        return self

    def with_submission_outcome(
        self,
        status: Literal["SENT", "UNCERTAIN", "BLOCKED"],
        *,
        single_use_url: str | None,
        issues: tuple[NonEmptyText, ...],
    ) -> Self:
        """Return a newly validated attempt outcome while preserving its identity."""
        return type(self)(
            schema_version=self.schema_version,
            status=status,
            project_id=self.project_id,
            supplier=self.supplier,
            handoff=self.handoff,
            handoff_sha256=self.handoff_sha256,
            payload_sha256=self.payload_sha256,
            attempt_receipt=self.attempt_receipt,
            single_use_url=single_use_url,
            issues=issues,
            purchase_authorized=self.purchase_authorized,
            build_authorized=self.build_authorized,
        )

    def with_handoff_path(self, handoff: RepositoryPath) -> Self:
        """Return a newly validated view for the same attempt at its requested path."""
        return type(self)(
            schema_version=self.schema_version,
            status=self.status,
            project_id=self.project_id,
            supplier=self.supplier,
            handoff=handoff,
            handoff_sha256=self.handoff_sha256,
            payload_sha256=self.payload_sha256,
            attempt_receipt=self.attempt_receipt,
            single_use_url=self.single_use_url,
            issues=self.issues,
            purchase_authorized=self.purchase_authorized,
            build_authorized=self.build_authorized,
        )
