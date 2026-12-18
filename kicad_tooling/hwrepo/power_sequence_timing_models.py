"""Project-reviewed timing bounds for mapped power sequences."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, StrictModel

Milliseconds = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class PowerStageTiming(StrictModel):
    """Bounds measured from the same stage enable assertion."""

    output_valid_latest_ms: Milliseconds
    power_good_earliest_ms: Milliseconds
    basis: NonEmptyText
    power_good_latest_ms: Milliseconds | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def ordered_power_good_bounds(self) -> "PowerStageTiming":
        if (
            self.power_good_latest_ms is not None
            and self.power_good_latest_ms < self.power_good_earliest_ms
        ):
            raise ValueError("Latest power-good time must be at least the earliest time")
        return self


class PowerDependencyTiming(StrictModel):
    """Minimum propagation and required output-valid to enable separation."""

    propagation_minimum_ms: Milliseconds
    required_separation_ms: Milliseconds
    basis: NonEmptyText
    propagation_maximum_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    enable_deadline_ms: Milliseconds | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def complete_deadline_bounds(self) -> "PowerDependencyTiming":
        if self.enable_deadline_ms is not None and self.propagation_maximum_ms is None:
            raise ValueError("Enable deadline requires maximum propagation and deadline bounds")
        if (
            self.propagation_maximum_ms is not None
            and self.propagation_maximum_ms < self.propagation_minimum_ms
        ):
            raise ValueError("Maximum propagation must be at least minimum propagation")
        return self
