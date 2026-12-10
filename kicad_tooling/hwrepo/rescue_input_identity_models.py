"""Typed local-rescue provenance records, separate from global verification receipts."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import model_validator

from .model_primitives import Digest, NonEmptyText, RepositoryPath, StrictModel

RescueInputRole = Literal[
    "repository_layout",
    "project_discovery",
    "selected_manifest",
    "toolchain_catalog",
    "test_contract",
    "selected_design",
    "cad_parser_input",
]


class RescueInputFileIdentity(StrictModel):
    """One configuration or parser input captured by the local-rescue route."""

    role: RescueInputRole
    path: RepositoryPath
    sha256: Digest | None
    source_state: Literal["AUTHORED", "DEFAULTED", "CAPTURED"]

    @model_validator(mode="after")
    def validate_source_state(self) -> Self:
        if self.source_state == "DEFAULTED":
            if self.role != "repository_layout" or self.sha256 is not None:
                raise ValueError("Only the absent repository layout may be defaulted")
        elif self.sha256 is None:
            raise ValueError("Captured rescue inputs require a source digest")
        return self


class RescueSourceFileIdentity(StrictModel):
    """One path and digest in the selected island's source-root inventory."""

    path: RepositoryPath
    sha256: Digest


class RescueInputIdentityManifest(StrictModel):
    """Input provenance and closeout state for one non-authoritative rescue run."""

    schema_version: Literal["1"] = "1"
    project_id: NonEmptyText
    selected_manifest: RepositoryPath | None
    capture_state: Literal["COMPLETE", "INCOMPLETE"]
    closeout_state: Literal["NOT_CHECKED", "CURRENT", "STALE", "INCOMPLETE"]
    source_roots: tuple[RepositoryPath, ...] = ()
    inputs: tuple[RescueInputFileIdentity, ...] = ()
    source_files: tuple[RescueSourceFileIdentity, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def validate_input_rows(self) -> Self:
        input_keys = [(row.role, row.path) for row in self.inputs]
        if len(input_keys) != len(set(input_keys)):
            raise ValueError("Rescue input identities must be unique by role and path")
        source_paths = tuple(row.path for row in self.source_files)
        if source_paths != tuple(sorted(set(source_paths))):
            raise ValueError("Rescue source identities must be unique and path-sorted")
        if self.capture_state == "COMPLETE" and self.selected_manifest is None:
            raise ValueError("Complete rescue input capture requires a selected manifest")
        if self.closeout_state == "STALE" and not self.issues:
            raise ValueError("Stale rescue input closeout requires an issue")
        return self
