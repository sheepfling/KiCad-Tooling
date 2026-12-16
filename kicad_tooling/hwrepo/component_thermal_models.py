"""Project-authored steady-state thermal bounds for a mounted component."""

from typing import Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class ComponentThermalBudget(StrictModel):
    """Use a reviewed junction-to-ambient or body-to-ambient thermal model."""

    maximum_ambient_c: Annotated[float, Field(ge=-273.15, allow_inf_nan=False)]
    maximum_component_c: Annotated[float, Field(gt=-273.15, allow_inf_nan=False)]
    thermal_resistance_c_per_w: ElectricalPositive
    thermal_model_basis: NonEmptyText
