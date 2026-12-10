"""Typed, read-only onboarding review before an explicit project import."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Literal, Self

from pydantic import Field, model_validator

from .diagnostics_models import DiagnosticReport
from .model_primitives import Digest, Identifier, StrictModel
from .project_models import ProjectImportReport, ProjectKind, ToolchainRecord
from .source_state_models import (
    SerializedPathDigestInventory,
    freeze_path_digest_inventory,
)


class ImportReviewFile(StrictModel):
    path: str
    role: Literal["PROJECT", "SCHEMATIC", "PCB", "LIBRARY", "OTHER", "UNSUPPORTED"]
    disposition: Literal["INCLUDED", "EXCLUDED", "MISSING", "UNSUPPORTED"]
    sha256: Digest | None = None
    reason: str = ""


class ImportReviewDependency(StrictModel):
    source_location: str
    kind: Literal["LIBRARY", "MODEL"]
    reference: str
    status: Literal[
        "PROJECT_LOCAL",
        "PINNED_LIBRARY",
        "EMBEDDED_DECLARED",
        "MISSING",
        "NONPORTABLE",
        "UNRESOLVED",
    ]
    issue: str = ""


class ImportReviewReport(StrictModel):
    schema_version: Literal["1"] = "1"
    lane: Literal["IMPORT_REVIEW"] = "IMPORT_REVIEW"
    build_authorized: Literal[False] = False
    copied: Literal[False] = False
    status: Literal["PREVIEW_CLEAR", "NEEDS_WORK", "UNSUPPORTED_FORMAT"]
    project_id: Identifier
    source_project: str
    source_project_sha256: Digest | None = None
    source_kind: ProjectKind | None = None
    toolchain_id: Identifier
    toolchain: ToolchainRecord | None = None
    repository_inputs_sha256: SerializedPathDigestInventory = Field(default_factory=dict)
    preview: ProjectImportReport
    diagnosis: DiagnosticReport
    files: tuple[ImportReviewFile, ...] = ()
    dependencies: tuple[ImportReviewDependency, ...] = ()
    issues: tuple[str, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_hash_inventories(self) -> Self:
        """Keep retained source and rendered-artifact identities immutable."""
        object.__setattr__(
            self,
            "repository_inputs_sha256",
            freeze_path_digest_inventory(self.repository_inputs_sha256),
        )
        object.__setattr__(
            self,
            "artifacts_sha256",
            freeze_path_digest_inventory(self.artifacts_sha256),
        )
        return self

    @model_validator(mode="after")
    def validate_status_against_route(self) -> Self:
        """Keep the saved disposition aligned with its format and child reports."""
        source_suffix = PurePosixPath(self.source_project.replace("\\", "/")).suffix
        source_is_project = source_suffix == ".kicad_pro"
        expected = (
            "UNSUPPORTED_FORMAT"
            if not source_is_project
            else "PREVIEW_CLEAR"
            if self.preview.status == "PASS" and self.diagnosis.status == "PASS"
            else "NEEDS_WORK"
        )
        if self.status != expected:
            raise ValueError(
                "Import review status must match its source format, preview, and diagnosis"
            )
        return self
