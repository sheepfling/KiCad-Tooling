"""Project-authored power-good pull-up requirements."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, StrictModel
from .power_sequence_voltage_models import (
    PowerGoodHighLeakage,
    PowerGoodHighSourceLoad,
    PowerGoodLowSourceLoad,
    PowerGoodResistorPowerLimit,
    PowerGoodResistorVoltageLimit,
    PowerGoodSinkLimits,
    PowerGoodSupplyVoltage,
)


class PowerGoodPullupRequirement(StrictModel):
    """One fitted, direct resistor from power-good to a reviewed supply net."""

    reference: Identifier
    footprint: NonEmptyText
    supply_net: NetName
    minimum_ohms: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    maximum_ohms: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    basis: NonEmptyText
    part_id: Identifier | None = Field(default=None, exclude_if=lambda value: value is None)

    tolerance_percent: Annotated[float, Field(ge=0, lt=100, allow_inf_nan=False)] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    supply_voltage: PowerGoodSupplyVoltage | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    sink_limits: PowerGoodSinkLimits | None = Field(default=None, exclude_if=lambda v: v is None)
    high_leakage: PowerGoodHighLeakage | None = Field(default=None, exclude_if=lambda v: v is None)
    high_source_load: PowerGoodHighSourceLoad | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    low_source_load: PowerGoodLowSourceLoad | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    resistor_power_limit: PowerGoodResistorPowerLimit | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    resistor_voltage_limit: PowerGoodResistorVoltageLimit | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def ordered_bounds(self) -> "PowerGoodPullupRequirement":
        if self.minimum_ohms > self.maximum_ohms:
            raise ValueError("Pull-up maximum resistance must be at least the minimum")
        if self.high_leakage is not None and self.supply_voltage is None:
            raise ValueError("Power-good high leakage requires supply voltage bounds")
        if self.high_source_load is not None and self.supply_voltage is None:
            raise ValueError("Power-good high source load requires supply voltage bounds")
        if self.resistor_power_limit is not None and self.sink_limits is None:
            raise ValueError("Power-good resistor power requires sink limits and supply bounds")
        if self.resistor_voltage_limit is not None and self.sink_limits is None:
            raise ValueError("Power-good resistor voltage requires sink limits and supply bounds")
        if self.low_source_load is not None and self.sink_limits is None:
            raise ValueError("Power-good low source load requires sink limits")
        if self.sink_limits is not None:
            if self.supply_voltage is None:
                raise ValueError("Power-good sink limits require supply voltage bounds")
            if self.supply_voltage.maximum_v < self.sink_limits.low_minimum_v:
                raise ValueError("Power-good low voltage exceeds the pull-up supply")
        return self
