"""Reviewed thermal scope for a capacitor ripple-loss model."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel

TemperatureC = Annotated[float, Field(ge=-273.15, allow_inf_nan=False)]


class CapacitorEsrTemperatureScope(StrictModel):
    """Temperature bounds covered by every band's reviewed ESR maximum."""

    minimum_ambient_c: TemperatureC
    minimum_esr_c: TemperatureC
    maximum_esr_c: TemperatureC
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_scope(self) -> "CapacitorEsrTemperatureScope":
        if self.minimum_esr_c > self.maximum_esr_c:
            raise ValueError("ESR temperature bounds must be ordered")
        return self


class CapacitorRippleThermal(StrictModel):
    """Bound a single reviewed capacitor thermal node under steady ripple."""

    maximum_ambient_c: TemperatureC
    maximum_node_c: TemperatureC
    thermal_resistance_c_per_w: ElectricalPositive
    maximum_other_loss_w: NonNegativeMeasure
    node_basis: NonEmptyText
    thermal_basis: NonEmptyText
    other_loss_basis: NonEmptyText
    esr_temperature_scope: CapacitorEsrTemperatureScope | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def ordered_ambient(self) -> "CapacitorRippleThermal":
        if self.esr_temperature_scope is not None and (
            self.esr_temperature_scope.minimum_ambient_c > self.maximum_ambient_c
        ):
            raise ValueError("Ambient temperature bounds must be ordered")
        return self
