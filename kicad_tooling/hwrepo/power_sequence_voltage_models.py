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
