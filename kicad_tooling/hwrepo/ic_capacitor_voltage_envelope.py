"""Reviewed voltage envelope for an exact mapped decoupling capacitor."""

from typing import Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class IcCapacitorVoltageEnvelope(StrictModel):
    """Project-authored working rating and worst-case voltage across a capacitor."""

    rated_working_voltage_v: ElectricalPositive
    maximum_expected_voltage_v: NonNegativeMeasure
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    rating_basis: NonEmptyText
    stress_basis: NonEmptyText
