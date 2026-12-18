"""Reviewed static high-state bounds for power-good pull-ups."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import FiniteMeasure, NonEmptyText, StrictModel


class PowerGoodSupplyVoltage(StrictModel):
    """Guaranteed pull-up supply range under the stated conditions."""

    minimum_v: FiniteMeasure
    maximum_v: FiniteMeasure
    maximum_drop_v: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "PowerGoodSupplyVoltage":
        if self.minimum_v > self.maximum_v:
            raise ValueError("Pull-up supply voltage bounds must be ordered")
        return self


class PowerGoodReceiverVoltage(StrictModel):
    """Reviewed downstream input high threshold and absolute upper limit."""

    high_required_v: FiniteMeasure
    absolute_maximum_v: FiniteMeasure
    source: NonEmptyText
    conditions: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "PowerGoodReceiverVoltage":
        if self.high_required_v > self.absolute_maximum_v:
            raise ValueError("Input high requirement must not exceed its absolute maximum")
        return self


class PowerGoodSinkLimits(StrictModel):
    """Guaranteed low-state voltage and sink capability for the PG output."""

    low_minimum_v: FiniteMeasure
    low_maximum_v: FiniteMeasure
    sink_capacity_ma: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "PowerGoodSinkLimits":
        if self.low_minimum_v > self.low_maximum_v:
            raise ValueError("Power-good low voltage bounds must be ordered")
        return self


class PowerGoodHighLeakage(StrictModel):
    """Maximum total current drawn from the released power-good net."""

    maximum_sink_ua: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText


class PowerGoodHighSourceLoad(StrictModel):
    """Maximum external current injected into the released power-good net."""

    maximum_source_ua: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText


class PowerGoodLowSourceLoad(StrictModel):
    """Maximum additional current injected into the asserted output net."""

    maximum_source_ma: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText


class PowerGoodResistorPowerLimit(StrictModel):
    """Reviewed derated continuous allowance for the asserted pull-up."""

    allowable_w: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText


class PowerGoodResistorVoltageLimit(StrictModel):
    """Reviewed allowable continuous voltage across the pull-up resistor."""

    allowable_v: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText


class PowerGoodReceiverLowLimits(StrictModel):
    """Reviewed receiver low threshold and absolute lower limit."""

    absolute_minimum_v: FiniteMeasure
    low_maximum_v: FiniteMeasure
    source: NonEmptyText
    conditions: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "PowerGoodReceiverLowLimits":
        if self.absolute_minimum_v > self.low_maximum_v:
            raise ValueError("Receiver absolute minimum must not exceed its low threshold")
        return self


class PowerGoodRiseTime(StrictModel):
    """Reviewed lumped-RC assumptions for reaching the receiver high threshold."""

    maximum_capacitance_pf: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    initial_minimum_v: FiniteMeasure
    maximum_rise_us: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText


class PowerGoodFallTime(StrictModel):
    """Reviewed resistive sink model for the asserted transition."""

    maximum_capacitance_pf: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    maximum_sink_ohms: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    initial_maximum_v: FiniteMeasure
    low_required_v: FiniteMeasure
    maximum_source_ua: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    maximum_fall_us: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "PowerGoodFallTime":
        if self.low_required_v <= 0 or self.initial_maximum_v <= self.low_required_v:
            raise ValueError("Fall-time initial voltage must exceed the low threshold")
        return self


class PowerGoodClampCurrentLimit(StrictModel):
    """Reviewed minimum conducting clamp voltage and allowable injection current."""

    clamp_minimum_v: FiniteMeasure
    allowable_injection_ma: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText


class PowerGoodOffSourceLoad(StrictModel):
    """Maximum simultaneous additional current into the unpowered input clamp."""

    maximum_source_ma: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    source: NonEmptyText
    conditions: NonEmptyText


class PowerGoodPowerOffLimits(StrictModel):
    """Reviewed simultaneous supply and receiver limits while the receiver is off."""

    pullup_maximum_v: FiniteMeasure
    receiver_absolute_maximum_v: FiniteMeasure
    source: NonEmptyText
    conditions: NonEmptyText
    clamp_current: PowerGoodClampCurrentLimit | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    additional_source_load: PowerGoodOffSourceLoad | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def source_requires_clamp(self) -> "PowerGoodPowerOffLimits":
        if self.additional_source_load is not None and self.clamp_current is None:
            raise ValueError("Additional power-off source load requires a clamp current limit")
        return self
