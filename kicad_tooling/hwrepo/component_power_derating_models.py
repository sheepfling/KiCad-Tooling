"""Reviewed piecewise-linear component power derating curves."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, StrictModel

TemperatureC = Annotated[float, Field(ge=-273.15, allow_inf_nan=False)]
PowerW = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class PowerDeratingPoint(StrictModel):
    temperature_c: TemperatureC
    allowable_power_w: PowerW


class ComponentPowerDerating(StrictModel):
    """A source-reviewed curve at the declared temperature measurement point."""

    maximum_operating_temperature_c: TemperatureC
    temperature_basis: NonEmptyText
    curve_basis: NonEmptyText
    points: Annotated[tuple[PowerDeratingPoint, ...], Field(min_length=2)]
    thermal_reference: Literal["ambient", "component", "component-peak"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def ordered_curve(self) -> "ComponentPowerDerating":
        for left, right in zip(self.points, self.points[1:], strict=False):
            if left.temperature_c >= right.temperature_c:
                raise ValueError("Derating temperatures must strictly increase")
            if left.allowable_power_w < right.allowable_power_w:
                raise ValueError("Derating power must not increase with temperature")
        return self
