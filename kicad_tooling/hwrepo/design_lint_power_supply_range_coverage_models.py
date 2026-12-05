"""Typed source state for missing IC supply-range coverage decisions."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, RepositoryPath, StrictModel


class SupplyRangeCoverageConfiguration(StrictModel):
    """Policy and netlist provenance for the supply-range coverage prompt."""

    status: Literal["missing", "configured"]
    policy_path: RepositoryPath
    policy_sha256: Digest
    native_netlist_sha256: Digest

    @model_validator(mode="after")
    def source_state_is_complete(self) -> SupplyRangeCoverageConfiguration:
        if not self.policy_path:
            raise ValueError("The design-lint policy path is required")
        return self
