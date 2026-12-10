"""Typed native netlist captures, observations, and retained evidence identities."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pydantic import model_validator

from .model_primitives import Digest, Identifier, StrictModel
from .native_project_validation_models import ValidationSummary
from .netlist_contract_models import NetlistContract
from .source_state_models import SourceHashInventory, freeze_path_digest_inventory


@dataclass(frozen=True, slots=True)
class NativeNetlistCapture:
    """One exact XML source capture shared by native netlist consumers."""

    path: Path
    content: bytes
    sha256: Digest


@dataclass(frozen=True, slots=True)
class NativeNetlistObservation:
    """Parsed netlist and the exact captured bytes from which it was read."""

    capture: NativeNetlistCapture
    netlist: NetlistContract


class NativeNetlistEvidenceIdentity(StrictModel):
    """Exact bytes used to accept one native netlist export."""

    summary_sha256: Digest
    netlist_sha256: Digest
    command_sha256: Digest


class BoundNativeNetlistEvidence(StrictModel):
    """Named source-bound result of admitting a retained native netlist export."""

    project_id: Identifier
    source_hashes: SourceHashInventory
    summary: ValidationSummary
    observed: NetlistContract
    identity: NativeNetlistEvidenceIdentity

    @model_validator(mode="after")
    def freeze_and_check_project_identity(self) -> BoundNativeNetlistEvidence:
        if self.summary.project_id != self.project_id:
            raise ValueError("Bound native netlist summary belongs to another project")
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        return self
