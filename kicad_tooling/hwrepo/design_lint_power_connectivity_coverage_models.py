"""Typed source state for authored power endpoint coverage reviews."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, RepositoryPath, StrictModel


class PowerConnectivityCoverageConfiguration(StrictModel):
    """Current electrical-contract state for input, supply, and output coverage."""

    status: Literal["missing", "pending", "not_applicable", "unconfigured", "required"]
    electrical_requirements_path: RepositoryPath | None = None
    electrical_requirements_sha256: Digest | None = None
    native_netlist_sha256: Digest | None = None
    power_connectivity_configured: bool = False
    input_coverage_mode: (
        Literal["component_power_input_coverage", "component_supply_pin_coverage"] | None
    ) = None
    component_power_output_coverage: Literal["off", "required"] = "off"
    reason: str | None = None

    @model_validator(mode="after")
    def consistent_source_state(self) -> PowerConnectivityCoverageConfiguration:
        if (self.electrical_requirements_path is None) != (
            self.electrical_requirements_sha256 is None
        ):
            raise ValueError("Electrical-requirements path and digest must appear together")
        if (self.status == "required") != (self.input_coverage_mode is not None):
            raise ValueError("Required coverage state must identify its authored coverage mode")
        if self.status == "missing" and self.electrical_requirements_path is not None:
            raise ValueError("Missing electrical requirements cannot carry a source path")
        if self.status != "missing" and self.electrical_requirements_path is None:
            raise ValueError("A present electrical contract must be source-bound")
        if self.status in {"pending", "not_applicable"} and not self.reason:
            raise ValueError("Pending and not-applicable states need their authored reason")
        if self.status == "required" and not self.power_connectivity_configured:
            raise ValueError(
                "Required component coverage needs a configured power-connectivity map"
            )
        if (
            self.component_power_output_coverage == "required"
            and not self.power_connectivity_configured
        ):
            raise ValueError("Required output coverage needs a configured power-connectivity map")
        if self.power_connectivity_configured and self.status in {
            "missing",
            "pending",
            "not_applicable",
        }:
            raise ValueError("Unavailable power-connectivity states cannot be configured")
        return self
