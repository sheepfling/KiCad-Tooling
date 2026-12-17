"""Shared configuration for bounded resistor bypass screens."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, StrictModel


class ResistorBypassScreen(StrictModel):
    """Select a bounded series, direct-parallel, or parallel-chain screen."""

    maximum_parts: Annotated[int, Field(ge=1, le=3)] = 1
    maximum_resistance_ohm: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    basis: NonEmptyText
    include_parallel_direct: bool = Field(default=False, exclude_if=lambda value: not value)
    include_parallel_chains: bool = Field(default=False, exclude_if=lambda value: not value)

    @model_validator(mode="after")
    def valid_parallel_scope(self) -> "ResistorBypassScreen":
        if self.include_parallel_direct and self.maximum_parts != 1:
            raise ValueError("Parallel direct screening requires maximum_parts=1")
        if self.include_parallel_chains and (
            self.include_parallel_direct or self.maximum_parts < 2
        ):
            raise ValueError("Parallel chains require two or more parts and direct mode disabled")
        return self
