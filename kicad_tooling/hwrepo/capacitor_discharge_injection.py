"""Reviewed persistent injection into a passive discharge node."""

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, NonNegativeMeasure, StrictModel
from .power_path_models import PowerPathEndpointRequirement


class CapacitorDischargeInjection(StrictModel):
    """Maximum simultaneous current entering the discharging capacitor."""

    maximum_current_a: NonNegativeMeasure
    basis: NonEmptyText
    source_endpoint: PowerPathEndpointRequirement | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def require_source_role(self) -> "CapacitorDischargeInjection":
        if self.source_endpoint is not None and self.source_endpoint.role != "endpoint":
            raise ValueError("Discharge injection source must be an endpoint")
        return self
