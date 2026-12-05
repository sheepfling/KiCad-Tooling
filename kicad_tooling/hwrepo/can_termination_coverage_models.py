"""Typed project and source state for CAN termination coverage prompts."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .can_termination_models import CanTerminationAnalysis
from .model_primitives import Digest, NonEmptyText, RepositoryPath, StrictModel


class CanTerminationContractCoverageContext(StrictModel):
    """Project-authored CAN decision bound to its source and current native netlist."""

    status: Literal["NOT_CONFIGURED", "PENDING", "NOT_APPLICABLE", "REQUIRED", "BLOCKED"]
    source_path: RepositoryPath | None = None
    source_sha256: Digest | None = None
    netlist_sha256: Digest
    analysis: CanTerminationAnalysis | None = None
    decision_reason: NonEmptyText | None = None

    @model_validator(mode="after")
    def state_matches_authority(self) -> CanTerminationContractCoverageContext:
        if (self.source_path is None) != (self.source_sha256 is None):
            raise ValueError("CAN termination contract path and hash must be recorded together")
        if (self.status == "REQUIRED") != (self.analysis is not None):
            raise ValueError("Required CAN termination coverage needs its exact authored analysis")
        if self.status in {"PENDING", "NOT_APPLICABLE", "REQUIRED"} and self.source_path is None:
            raise ValueError("Authored CAN termination decisions need a bound contract source")
        if self.status == "BLOCKED" and self.analysis is not None:
            raise ValueError("Blocked CAN termination coverage cannot carry an analysis")
        if self.status in {"PENDING", "NOT_APPLICABLE"} and self.decision_reason is None:
            raise ValueError("Pending and not-applicable CAN decisions need their authored reason")
        return self
