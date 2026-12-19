"""Reviewed source and receiver parameters for mapped signal dividers."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import (
    ElectricalPositive,
    FiniteMeasure,
    NonEmptyText,
    NonNegativeMeasure,
    StrictModel,
)


class SignalDividerInputCurrent(StrictModel):
    """Signed DC current into the receiver, from a reviewed source."""

    minimum_a: FiniteMeasure
    maximum_a: FiniteMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> SignalDividerInputCurrent:
        if self.minimum_a > self.maximum_a:
            raise ValueError("Signal-divider input current range is reversed")
        return self


class SignalDividerSourceResistance(StrictModel):
    """Reviewed bounds for a resistive Thevenin source."""

    minimum_ohms: NonNegativeMeasure
    maximum_ohms: NonNegativeMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> SignalDividerSourceResistance:
        if self.minimum_ohms > self.maximum_ohms:
            raise ValueError("Signal-divider source resistance range is reversed")
        return self


class SignalDividerDrivingResistance(StrictModel):
    """Reviewed maximum resistance allowed at the receiver input."""

    maximum_ohms: ElectricalPositive
    basis: NonEmptyText


class SignalDividerAcquisitionBudget(StrictModel):
    """Reviewed single pole acquisition assumptions for a receiver."""

    maximum_sampling_capacitance_pf: ElectricalPositive
    maximum_switch_resistance_ohms: NonNegativeMeasure
    required_time_constants: ElectricalPositive
    available_acquisition_ns: ElectricalPositive
    maximum_input_step_v: ElectricalPositive | None = None
    maximum_residual_error_v: ElectricalPositive | None = None
    adc_resolution_bits: Annotated[int, Field(ge=1, le=32)] | None = None
    adc_full_scale_v: ElectricalPositive | None = None
    basis: NonEmptyText

    @model_validator(mode="after")
    def paired_error_budget(self) -> SignalDividerAcquisitionBudget:
        if (self.adc_resolution_bits is None) != (self.adc_full_scale_v is None):
            raise ValueError("ADC resolution and full scale must be supplied together")
        if self.adc_resolution_bits is not None and self.maximum_residual_error_v is not None:
            raise ValueError("Choose an explicit residual or an ADC half-LSB target")
        if self.adc_resolution_bits is not None and self.maximum_input_step_v is None:
            raise ValueError("ADC half-LSB acquisition requires a maximum input step")
        if (self.maximum_input_step_v is not None) != (
            self.maximum_residual_error_v is not None or self.adc_resolution_bits is not None
        ):
            raise ValueError("Acquisition step and residual error must be supplied together")
        return self
