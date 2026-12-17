"""Project-reviewed timing bounds for mapped power sequences."""

from typing import Annotated

from pydantic import Field

from .model_primitives import NonEmptyText, StrictModel

Milliseconds = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class PowerStageTiming(StrictModel):
    """Bounds measured from the same stage enable assertion."""

    output_valid_latest_ms: Milliseconds
    power_good_earliest_ms: Milliseconds
    basis: NonEmptyText


class PowerDependencyTiming(StrictModel):
    """Minimum propagation and required output-valid to enable separation."""

    propagation_minimum_ms: Milliseconds
    required_separation_ms: Milliseconds
    basis: NonEmptyText
