"""Reviewed DC bias and ripple peak bounds for a capacitor."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, NonNegativeMeasure, StrictModel

SignedVoltage = Annotated[float, Field(allow_inf_nan=False)]


class CapacitorRippleVoltageEnvelope(StrictModel):
    """Independent signed DC bias and peak ripple excursions."""

    minimum_dc_voltage_v: SignedVoltage
    maximum_dc_voltage_v: SignedVoltage
    maximum_positive_excursion_v: NonNegativeMeasure
    maximum_negative_excursion_v: NonNegativeMeasure
    bias_basis: NonEmptyText
    excursion_basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_bias(self) -> "CapacitorRippleVoltageEnvelope":
        if self.minimum_dc_voltage_v > self.maximum_dc_voltage_v:
            raise ValueError("DC bias bounds must be ordered")
        return self
