"""Reviewed thermal scope for a capacitor ripple-loss model."""

from typing import Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel

TemperatureC = Annotated[float, Field(ge=-273.15, allow_inf_nan=False)]


class CapacitorRippleThermal(StrictModel):
    """Bound a single reviewed capacitor thermal node under steady ripple."""

    maximum_ambient_c: TemperatureC
    maximum_node_c: TemperatureC
    thermal_resistance_c_per_w: ElectricalPositive
    maximum_other_loss_w: NonNegativeMeasure
    node_basis: NonEmptyText
    thermal_basis: NonEmptyText
    other_loss_basis: NonEmptyText
