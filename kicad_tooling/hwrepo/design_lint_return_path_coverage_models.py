"""Source-bound configuration state for PCB return-path review prompts."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, RepositoryPath, StrictModel


class PcbReturnPathCoverageConfiguration(StrictModel):
    """Electrical contract state relevant to connector return-path coverage."""

    status: Literal["missing", "pending", "not_applicable", "required"]
    electrical_requirements_path: RepositoryPath | None = None
    electrical_requirements_sha256: Digest | None = None
    native_netlist_sha256: Digest | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def consistent_source_state(self) -> PcbReturnPathCoverageConfiguration:
        if (self.electrical_requirements_path is None) != (
            self.electrical_requirements_sha256 is None
        ):
            raise ValueError("Electrical-requirements path and digest must appear together")
        if self.status == "missing" and self.electrical_requirements_path is not None:
            raise ValueError("Missing electrical requirements cannot carry a source path")
        if self.status != "missing" and self.electrical_requirements_path is None:
            raise ValueError("A present electrical contract must be source-bound")
        if self.status in {"pending", "not_applicable"} and not self.reason:
            raise ValueError("Pending and not-applicable states need their authored reason")
        if self.status == "required" and self.reason is not None:
            raise ValueError("Required PCB return paths cannot carry a pending reason")
        return self
