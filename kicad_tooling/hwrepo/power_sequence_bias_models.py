"""Project-authored power-good pull-up requirements."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, StrictModel
from .power_sequence_voltage_models import PowerGoodSupplyVoltage


class PowerGoodPullupRequirement(StrictModel):
    """One fitted, direct resistor from power-good to a reviewed supply net."""

    reference: Identifier
    footprint: NonEmptyText
    supply_net: NetName
    minimum_ohms: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    maximum_ohms: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    basis: NonEmptyText
    part_id: Identifier | None = Field(default=None, exclude_if=lambda value: value is None)

    supply_voltage: PowerGoodSupplyVoltage | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def ordered_bounds(self) -> "PowerGoodPullupRequirement":
        if self.minimum_ohms > self.maximum_ohms:
            raise ValueError("Pull-up maximum resistance must be at least the minimum")
        return self
