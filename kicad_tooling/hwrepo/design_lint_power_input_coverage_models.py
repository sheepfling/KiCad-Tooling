"""Typed source state for fitted IC power-input coverage review."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, RepositoryPath, StrictModel


class PowerInputCoverageConfiguration(StrictModel):
    """Current electrical-contract state used by the coverage-configuration lint."""

    status: Literal["missing", "pending", "not_applicable", "unconfigured", "required"]
    electrical_requirements_path: RepositoryPath | None = None
    electrical_requirements_sha256: Digest | None = None
    native_netlist_sha256: Digest | None = None
    coverage_mode: (
        Literal["component_power_input_coverage", "component_supply_pin_coverage"] | None
    ) = None
    reason: str | None = None

    @model_validator(mode="after")
    def consistent_source_state(self) -> PowerInputCoverageConfiguration:
        if (self.electrical_requirements_path is None) != (
            self.electrical_requirements_sha256 is None
        ):
            raise ValueError("Electrical-requirements path and digest must appear together")
        if (self.status == "required") != (self.coverage_mode is not None):
            raise ValueError("Required coverage state must identify its authored coverage mode")
        if self.status == "missing" and self.electrical_requirements_path is not None:
            raise ValueError("Missing electrical requirements cannot carry a source path")
        if self.status != "missing" and self.electrical_requirements_path is None:
            raise ValueError("A present electrical contract must be source-bound")
        if self.status in {"pending", "not_applicable"} and not self.reason:
            raise ValueError("Pending and not-applicable states need their authored reason")
        return self
