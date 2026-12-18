"""Reviewed continuous ripple-frequency ranges."""

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorRippleFrequencyRange(StrictModel):
    """An inclusive operating-frequency range requiring band coverage."""

    minimum_hz: ElectricalPositive
    maximum_hz: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_range(self) -> "CapacitorRippleFrequencyRange":
        if self.minimum_hz > self.maximum_hz:
            raise ValueError("Ripple frequency range bounds must be ordered")
        return self
