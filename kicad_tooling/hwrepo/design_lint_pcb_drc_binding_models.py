"""Serialized source records for blocked direct PCB DRC candidate admission."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NonEmptyText,
    NonNegativeCount,
    RepositoryPath,
    StrictModel,
)
from .project_models import ProjectKind
from .source_state_models import (
    SerializedPathDigestInventory,
    freeze_path_digest_inventory,
)

PcbDrcCandidateSourceBindingFailureCode = Literal[
    "current_source_missing",
    "project_identity_mismatch",
    "project_kind_mismatch",
    "not_pcb_project",
    "coach_source_inventory_mismatch",
    "candidate_source_evidence_missing",
    "candidate_kicad_version_mismatch",
    "candidate_project_kind_mismatch",
    "candidate_source_missing_or_stale",
]


class PcbDrcCandidateSourceFileEvidence(StrictModel):
    """One candidate-owned path and digest retained by the source comparison."""

    path: RepositoryPath
    sha256: Digest


class PcbDrcCandidateSourceRecord(StrictModel):
    """The source facts extracted from one direct PCB DRC candidate."""

    rule_id: Identifier
    kicad_version: NonEmptyText | None
    project_kind: ProjectKind | None
    source_inputs: tuple[PcbDrcCandidateSourceFileEvidence, ...] | None


class PcbDrcCurrentSourceEvidence(StrictModel):
    """Current PCB project source identity used for the candidate admission check."""

    project_id: Identifier
    project_kind: ProjectKind
    kicad_version: NonEmptyText
    source_hashes: SerializedPathDigestInventory

    @model_validator(mode="after")
    def freeze_source_hashes(self) -> PcbDrcCurrentSourceEvidence:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        return self


class PcbDrcCandidateSourceBindingFailure(StrictModel):
    """One ordered typed reason the direct DRC candidates could not be admitted."""

    code: PcbDrcCandidateSourceBindingFailureCode
    candidate_index: NonNegativeCount | None = None
    source_path: RepositoryPath | None = None

    @model_validator(mode="after")
    def candidate_context_matches_failure(self) -> PcbDrcCandidateSourceBindingFailure:
        candidate_failure = self.code in {
            "candidate_source_evidence_missing",
            "candidate_kicad_version_mismatch",
            "candidate_project_kind_mismatch",
            "candidate_source_missing_or_stale",
        }
        if candidate_failure != (self.candidate_index is not None):
            raise ValueError("PCB DRC candidate failure requires matching candidate context")
        if (self.code == "candidate_source_missing_or_stale") != (self.source_path is not None):
            raise ValueError("PCB DRC source-path failure requires matching path context")
        return self


class PcbDrcCandidateSourceBindingEvidence(StrictModel):
    """Frozen comparison inputs and failures behind a blocked DRC source report."""

    requested_project_id: Identifier
    coach_project_id: Identifier
    coach_project_kind: ProjectKind | None
    coach_source_hashes: SerializedPathDigestInventory
    current_source: PcbDrcCurrentSourceEvidence | None
    candidates: Annotated[tuple[PcbDrcCandidateSourceRecord, ...], Field(min_length=1)]
    failures: Annotated[tuple[PcbDrcCandidateSourceBindingFailure, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def validate_snapshot_references(self) -> PcbDrcCandidateSourceBindingEvidence:
        object.__setattr__(
            self, "coach_source_hashes", freeze_path_digest_inventory(self.coach_source_hashes)
        )
        for failure in self.failures:
            index = failure.candidate_index
            if index is not None and index >= len(self.candidates):
                raise ValueError("PCB DRC failure references a missing candidate source record")
            if index is None:
                continue
            if failure.code == "candidate_source_missing_or_stale":
                candidate = self.candidates[index]
                paths = tuple(source.path for source in candidate.source_inputs or ())
                if failure.source_path not in paths:
                    raise ValueError("PCB DRC failure path must belong to its candidate")
        return self
