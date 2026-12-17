"""Shared configuration for bounded resistor bypass screens."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, StrictModel
from .resistor_tolerance_models import ResistorTolerance, validate_resistor_tolerances


class ResistorBypassScreen(StrictModel):
    """Select a bounded series, direct-parallel, or parallel-chain screen."""

    maximum_parts: Annotated[int, Field(ge=1, le=3)] = 1
    maximum_resistance_ohm: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    basis: NonEmptyText
    include_parallel_direct: bool = Field(default=False, exclude_if=lambda value: not value)
    include_parallel_chains: bool = Field(default=False, exclude_if=lambda value: not value)
    parallel_tolerance_fraction: Annotated[
        float | None, Field(ge=0, lt=1, allow_inf_nan=False, exclude_if=lambda value: value is None)
    ] = None
    parallel_tolerance_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    maximum_terminal_voltage_v: Annotated[
        float | None, Field(ge=0, allow_inf_nan=False, exclude_if=lambda value: value is None)
    ] = None
    terminal_voltage_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    resistor_tolerances: tuple[ResistorTolerance, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def valid_parallel_scope(self) -> "ResistorBypassScreen":
        if self.include_parallel_direct and self.maximum_parts != 1:
            raise ValueError("Parallel direct screening requires maximum_parts=1")
        if self.include_parallel_chains and (
            self.include_parallel_direct or self.maximum_parts < 2
        ):
            raise ValueError("Parallel chains require two or more parts and direct mode disabled")
        if (self.parallel_tolerance_fraction is None) != (self.parallel_tolerance_basis is None):
            raise ValueError("Parallel tolerance requires a fraction and basis")
        if self.parallel_tolerance_fraction is not None and not (
            self.include_parallel_direct or self.include_parallel_chains
        ):
            raise ValueError("Parallel tolerance requires a parallel screen")
        if (self.maximum_terminal_voltage_v is None) != (self.terminal_voltage_basis is None):
            raise ValueError("Terminal voltage requires a basis")
        if self.maximum_terminal_voltage_v is not None and (
            not self.include_parallel_chains or not self.resistor_tolerances
        ):
            raise ValueError("Terminal voltage requires individual parallel resistor tolerances")
        validate_resistor_tolerances(self.resistor_tolerances)
        if self.resistor_tolerances and (
            not self.include_parallel_chains or self.parallel_tolerance_fraction is not None
        ):
            raise ValueError(
                "Individual tolerances require parallel chains without uniform tolerance"
            )
        return self
