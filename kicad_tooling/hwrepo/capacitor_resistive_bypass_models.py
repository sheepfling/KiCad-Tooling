"""Reviewed bounds for resistive bridges around a mapped resistor."""

from typing import Annotated

from pydantic import Field

from .model_primitives import NonEmptyText, StrictModel


class CapacitorResistiveBypass(StrictModel):
    """Limit the resistor-chain screen to an explicit resistance and length."""

    maximum_parts: Annotated[int, Field(ge=1, le=3)] = 1
    maximum_resistance_ohm: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    basis: NonEmptyText
