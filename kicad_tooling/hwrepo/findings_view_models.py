"""Typed, source-bound visual review records."""

from __future__ import annotations

import hashlib
from typing import Literal, Self

from pydantic import Field, model_validator

from .contracts import model_json_bytes
from .finding_evidence import FindingEvidence, freeze_finding_evidence
from .model_primitives import (
    Digest,
    FiniteMeasure,
    Identifier,
    NonEmptyText,
    RepositoryPath,
    StrictModel,
)
from .source_state_models import (
    SerializedPathDigestInventory,
    freeze_source_artifact_hash_indexes,
)


class FindingMarker(StrictModel):
    drawing: Literal["schematic", "pcb"]
    x_mm: FiniteMeasure
    y_mm: FiniteMeasure
    detail: str = ""
    drawing_file: RepositoryPath | None = None
    sheet_instance_path: NonEmptyText | None = None


class ReviewFinding(StrictModel):
    origin: Literal["ERC", "DRC", "DESIGN_LINT"]
    rule: NonEmptyText
    severity: NonEmptyText
    title: NonEmptyText
    description: str = ""
    fingerprint: Digest | None = None
    evidence: FindingEvidence = Field(default_factory=dict)
    markers: tuple[FindingMarker, ...] = ()
    unmapped_reason: str | None = None

    @model_validator(mode="after")
    def freeze_evidence(self) -> Self:
        object.__setattr__(self, "evidence", freeze_finding_evidence(self.evidence))
        return self


def finding_fingerprint(finding: ReviewFinding) -> str:
    """Use the explicit finding identity or its stable typed payload digest."""
    return finding.fingerprint or hashlib.sha256(model_json_bytes(finding)).hexdigest()


class ReviewDrawing(StrictModel):
    kind: Literal["schematic", "pcb"]
    file: str
    source_artifact: str
    sha256: Digest
    width_mm: FiniteMeasure
    height_mm: FiniteMeasure
    mapping_supported: bool
    sheet_instance_path: NonEmptyText | None = None
    sheet_path: tuple[NonEmptyText, ...] = ()
    schematic_source: RepositoryPath | None = None
    schematic_source_sha256: Digest | None = None


class ReviewDrawingCapture(StrictModel):
    """A validated drawing identity retained with the exact SVG bytes."""

    drawing: ReviewDrawing
    content: bytes

    @model_validator(mode="after")
    def digest_matches_content(self) -> ReviewDrawingCapture:
        if hashlib.sha256(self.content).hexdigest() != self.drawing.sha256:
            raise ValueError("Review drawing digest does not match its retained SVG bytes")
        return self


class FindingsViewReport(StrictModel):
    """A review artifact, not a design approval or a new check outcome."""

    schema_version: Literal["1"] = "1"
    lane: Literal["FINDINGS_VIEW"] = "FINDINGS_VIEW"
    project_id: Identifier
    native_status: Literal["PASS", "FAIL"]
    lint_status: Literal["NOT_SUPPLIED", "PASS", "REVIEW", "FAIL", "BLOCKED"]
    native_summary: str
    native_summary_sha256: Digest
    lint_report: str | None = None
    lint_report_sha256: Digest | None = None
    source_hashes: SerializedPathDigestInventory
    drawings: tuple[ReviewDrawing, ...] = ()
    findings: tuple[ReviewFinding, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)
    build_authorized: Literal[False] = False

    @model_validator(mode="after")
    def freeze_digest_inventories(self) -> Self:
        return freeze_source_artifact_hash_indexes(self)
