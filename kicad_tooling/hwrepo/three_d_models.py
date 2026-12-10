"""Typed contracts for PCB 3D model inventory, assignment, and export."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .command_evidence_models import (
    CommandEvidenceInventory,
    freeze_command_evidence_inventory,
)
from .diagnostics_models import DiagnosticFinding
from .model_primitives import (
    Digest,
    Identifier,
    NonEmptyText,
    PositiveCount,
    RepositoryPath,
    StrictModel,
)
from .source_state_models import (
    SerializedPathDigestInventory,
    freeze_path_digest_inventory,
)

Resolution = Literal[
    "source_present",
    "toolchain_dependent",
    "embedded_present",
    "broken",
]
InventoryStatus = Literal["READY", "REVIEW", "FAIL"]
ExportMode = Literal["inspect", "generate"]
ExportStatus = Literal["PASS", "FAIL", "ERROR"]
SelectedRunner = Literal["none", "local", "container"]
ThreeDView = Literal[
    "top",
    "bottom",
    "left",
    "right",
    "front",
    "back",
    "angled",
    "angled-90",
    "angled-180",
    "angled-270",
]
THREE_D_VIEWS: tuple[ThreeDView, ...] = (
    "top",
    "bottom",
    "left",
    "right",
    "front",
    "back",
    "angled",
    "angled-90",
    "angled-180",
    "angled-270",
)
DEFAULT_THREE_D_VIEWS: tuple[ThreeDView, ...] = THREE_D_VIEWS


class ModelAssignment(StrictModel):
    """A raw observed model reference and its static source-resolution finding."""

    # Preserve raw paths, including nonportable values, so failed references
    # remain diagnosable. Only a resolved source_path is a repository path.
    path: str
    line: PositiveCount
    resolution: Resolution
    source_path: RepositoryPath | None = None
    hidden: bool = False
    reason: str | None = None


class FootprintModels(StrictModel):
    """Observed footprint metadata; malformed identifiers remain diagnosable."""

    reference: str
    footprint_id: str
    line: PositiveCount
    models: tuple[ModelAssignment, ...]
    candidate_assets: tuple[RepositoryPath, ...]
    status: InventoryStatus


class ModelInventoryReport(StrictModel):
    """Static model assignments, without native geometry or manufacturing approval."""

    schema_version: Literal["1"] = "1"
    scope: Literal["static_inventory"] = "static_inventory"
    build_authorized: Literal[False] = False
    project_id: Identifier
    board: RepositoryPath
    status: InventoryStatus
    footprints: tuple[FootprintModels, ...]
    findings: tuple[DiagnosticFinding, ...]
    next_actions: tuple[NonEmptyText, ...]


class ThreeDReport(StrictModel):
    """A versioned 3D receipt for one board and source snapshot, never an approval."""

    schema_version: Literal["1"] = "1"
    build_authorized: Literal[False] = False
    project_id: Identifier
    mode: ExportMode
    assembly_variant: NonEmptyText | None = None
    status: ExportStatus
    run_directory: NonEmptyText
    toolchain_id: Identifier | None = None
    kicad_version: NonEmptyText | None = None
    runner: SelectedRunner = "none"
    board: RepositoryPath | None = None
    source_sha256: SerializedPathDigestInventory = Field(default_factory=dict)
    models: ModelInventoryReport | None = None
    commands: CommandEvidenceInventory = Field(default_factory=dict)
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)
    next_actions: tuple[NonEmptyText, ...] = ()
    error: str | None = None

    @model_validator(mode="after")
    def freeze_evidence_indexes(self) -> ThreeDReport:
        object.__setattr__(
            self,
            "source_sha256",
            freeze_path_digest_inventory(self.source_sha256),
        )
        object.__setattr__(
            self,
            "commands",
            freeze_command_evidence_inventory(self.commands),
        )
        object.__setattr__(
            self,
            "artifacts_sha256",
            freeze_path_digest_inventory(self.artifacts_sha256),
        )
        return self


class ModelMapAssignment(StrictModel):
    """An exact placed-footprint reference mapped to reviewed model source."""

    reference: Annotated[str, Field(min_length=1)]
    model: str
    candidate_assets: tuple[RepositoryPath, ...] = ()
    model_sha256: Digest | None = None


class ModelMap(StrictModel):
    """Explicit assignments bound to the board bytes that the author reviewed."""

    schema_version: Literal["1"] = "1"
    project_id: Identifier
    board_sha256: Digest
    manifest_sha256: Digest
    assignments: Annotated[tuple[ModelMapAssignment, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_references(self) -> ModelMap:
        references = [item.reference for item in self.assignments]
        if len(references) != len(set(references)):
            raise ValueError("Map has duplicate footprint references")
        return self


class ModelPopulationReport(StrictModel):
    """A model plan/edit result plus any separate journal-finalization failure."""

    schema_version: Literal["1"] = "1"
    build_authorized: Literal[False] = False
    checks_required: Literal[True] = True
    status: Literal["DRAFT", "PLAN", "APPLIED", "FAIL", "ERROR"]
    project_id: Identifier
    run_directory: NonEmptyText
    board: RepositoryPath | None = None
    manifest: RepositoryPath | None = None
    board_sha256: Digest | None = None
    manifest_sha256: Digest | None = None
    draft_map: str | None = None
    locked_map: str | None = None
    model_sha256: SerializedPathDigestInventory = Field(default_factory=dict)
    board_diff: str = ""
    manifest_diff: str = ""
    review_notice: NonEmptyText = (
        "A mapped path does not verify package identity, dimensions, orientation, "
        "offset or enclosure fit; inspect the generated geometry in KiCad."
    )
    next_commands: tuple[NonEmptyText, ...] = ()
    error: str | None = None
    receipt_error: NonEmptyText | None = None

    @model_validator(mode="after")
    def freeze_model_hashes(self) -> ModelPopulationReport:
        object.__setattr__(self, "model_sha256", freeze_path_digest_inventory(self.model_sha256))
        return self
