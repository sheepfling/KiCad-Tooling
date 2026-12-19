"""Reviewed peak source allowances for a loaded capacitor charge."""

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorLoadedSourcePeaks(StrictModel):
    """Forward source peaks only, without a finite delivery time window."""

    maximum_forward_current_a: ElectricalPositive
    current_basis: NonEmptyText
    maximum_forward_power_w: ElectricalPositive | None = None
    power_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def require_power_basis(self) -> "CapacitorLoadedSourcePeaks":
        if (self.maximum_forward_power_w is None) != (self.power_basis is None):
            raise ValueError("Forward power allowance requires its reviewed basis")
        return self
