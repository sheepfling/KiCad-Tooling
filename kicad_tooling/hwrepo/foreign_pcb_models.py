"""Typed contracts for review-required foreign PCB conversion."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .command_evidence_models import (
    CommandEvidenceInventory,
    freeze_command_evidence_inventory,
)
from .model_primitives import Digest, StrictModel
from .project_models import KiCadForeignImportSummary, ProjectImportReport, ToolchainRecord

ForeignFormat = Literal[
    "auto", "pads", "altium", "eagle", "cadstar", "fabmaster", "pcad", "solidworks"
]


class ForeignPcbReport(StrictModel):
    """Conversion evidence is intentionally weaker than an accepted native design."""

    schema_version: Literal["1", "2"] = "2"
    status: Literal["PASS", "FAIL"]
    review_required: Literal[True] = True
    build_authorized: Literal[False] = False
    project_id: str
    toolchain_id: str
    input_format: str
    source_file: str
    source_sha256: Digest | None = None
    toolchain_record: ToolchainRecord | None = None
    run_directory: str
    runner: Literal["none", "local", "container"] = "none"
    commands: Annotated[CommandEvidenceInventory, Field(default_factory=dict)]
    native_summary: KiCadForeignImportSummary | None = None
    board_sha256: Digest | None = None
    import_preview: ProjectImportReport | None = None
    next_command: str | None = None
    next_actions: tuple[str, ...] = ()
    error: str | None = None

    @model_validator(mode="after")
    def freeze_command_evidence(self) -> ForeignPcbReport:
        object.__setattr__(
            self,
            "commands",
            freeze_command_evidence_inventory(self.commands),
        )
        return self

    @model_validator(mode="after")
    def successful_selection_is_valid(self) -> ForeignPcbReport:
        if self.status != "PASS":
            return self
        if (
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", self.project_id) is None
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", self.toolchain_id) is None
            or self.input_format not in ForeignFormat.__args__
        ):
            raise ValueError("Successful conversion needs valid project, toolchain and format IDs")
        if self.source_sha256 is None or self.board_sha256 is None:
            raise ValueError("Successful conversion requires captured source and board digests")
        if self.runner == "none":
            raise ValueError("Successful conversion requires a selected native runner")
        version = self.commands.get("version")
        conversion = self.commands.get("convert")
        if (
            version is None
            or version.returncode != 0
            or version.error is not None
            or not version.stdout.strip()
        ):
            raise ValueError("Successful conversion requires a successful retained version command")
        if self.schema_version == "2":
            toolchain_record = self.toolchain_record
            if toolchain_record is None or toolchain_record.id != self.toolchain_id:
                raise ValueError(
                    "Schema 2 successful conversion requires its selected toolchain record"
                )
            if version.stdout.strip() != toolchain_record.kicad_version:
                raise ValueError("Observed KiCad version must match the retained toolchain record")
        if conversion is None or conversion.returncode != 0 or conversion.error is not None:
            raise ValueError("Successful conversion requires a successful retained import command")
        if self.native_summary is None or self.native_summary.errors:
            raise ValueError("Successful conversion requires an error-free native import summary")
        preview = self.import_preview
        if preview is None or preview.status != "PASS" or not preview.dry_run:
            raise ValueError("Successful conversion requires a passing dry-run import preview")
        if self.board_sha256 not in preview.copied_sha256.values():
            raise ValueError(
                "Successful conversion requires the captured board digest in its preview"
            )
        if self.error is not None or self.next_command is None or not self.next_command.strip():
            raise ValueError(
                "Successful conversion requires a review command and no retained error"
            )
        return self
