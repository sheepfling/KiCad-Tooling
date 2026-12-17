"""Reviewed limits for resistive bypass discovery around a fuse."""

from typing import Annotated

from pydantic import Field

from .model_primitives import NonEmptyText, StrictModel


class FuseBypassScreen(StrictModel):
    """Bound the number and resistance of fitted series resistor paths."""

    maximum_parts: Annotated[int, Field(ge=1, le=3)] = 1
    maximum_resistance_ohm: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText
