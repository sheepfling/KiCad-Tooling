"""Typed board endpoint observations attached to authored product harnesses."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, Identifier, RepositoryPath, StrictModel


class ProductHarnessProjectEvidence(StrictModel):
    """Identity and freshness of one explicitly selected board analysis receipt."""

    project_id: Identifier
    status: Literal[
        "CURRENT",
        "NOT_PROVIDED",
        "NOT_BOARD_PROJECT",
        "MISSING_PROJECT",
        "STALE",
        "UNKNOWN",
        "UNAVAILABLE",
        "UNREVIEWED",
        "PROJECT_MISMATCH",
    ]
    electrical_report_path: RepositoryPath | None = None
    electrical_report_sha256: Digest | None = None
    pcb_snapshot_path: RepositoryPath | None = None
    pcb_snapshot_sha256: Digest | None = None
    native_command_sha256: Digest | None = None
    probe_sha256: Digest | None = None
    analysis_status: Literal["PASS", "FAIL", "NOT_CONFIGURED"] | None = None
    issue: str | None = None

    @model_validator(mode="after")
    def current_evidence_is_bound(self) -> ProductHarnessProjectEvidence:
        if self.status == "CURRENT" and any(
            item is None
            for item in (
                self.electrical_report_path,
                self.electrical_report_sha256,
                self.pcb_snapshot_path,
                self.pcb_snapshot_sha256,
                self.native_command_sha256,
                self.probe_sha256,
            )
        ):
            raise ValueError(
                "Current harness board evidence requires report and native snapshot hashes"
            )
        return self


class ProductHarnessEndpointObservation(StrictModel):
    """One exact product terminal-to-pad lookup in one project's native snapshot."""

    harness_id: Identifier
    connection_id: Identifier
    endpoint: Literal["from", "to"]
    terminal_id: Identifier
    instance: str | None = None
    pin: str | None = None
    project_id: Identifier | None = None
    board_reference: str | None = None
    pad_reference: str | None = None
    net: str | None = None
    snapshot_sha256: Digest | None = None
    status: Literal[
        "OBSERVED",
        "NO_NET",
        "PAD_MISSING",
        "EXTERNAL",
        "PROJECT_MISSING",
        "NOT_BOARD_PROJECT",
        "NO_RECEIPT",
        "STALE",
        "UNKNOWN",
        "UNAVAILABLE",
        "UNREVIEWED",
        "PROJECT_MISMATCH",
        "OMITTED",
        "MISSING_TERMINAL",
        "AMBIGUOUS",
        "UNRESOLVED_INSTANCE",
    ]
    issue: str | None = None

    @model_validator(mode="after")
    def observed_pad_is_source_bound(self) -> ProductHarnessEndpointObservation:
        if self.status in {"OBSERVED", "NO_NET"} and any(
            item is None
            for item in (
                self.project_id,
                self.board_reference,
                self.pad_reference,
                self.pin,
                self.snapshot_sha256,
            )
        ):
            raise ValueError("Observed harness endpoints require an exact source-bound board pad")
        if self.status == "OBSERVED" and self.net is None:
            raise ValueError("An observed native PCB pad must have an assigned net")
        if self.status == "NO_NET" and self.net is not None:
            raise ValueError("A native pad without a net cannot record a net identity")
        return self
