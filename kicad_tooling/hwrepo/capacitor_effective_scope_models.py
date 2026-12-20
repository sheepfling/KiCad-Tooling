"""Reviewed bounds relating native nominal and effective capacitance."""

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorEffectiveScope(StrictModel):
    """Part-specific tolerance and effective-to-nominal factors over the service envelope."""

    tolerance_fraction: float = Field(ge=0, lt=1, allow_inf_nan=False)
    minimum_effective_factor: ElectricalPositive
    maximum_effective_factor: ElectricalPositive
    tolerance_basis: NonEmptyText
    effective_factor_basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_factors(self) -> "CapacitorEffectiveScope":
        if self.minimum_effective_factor > self.maximum_effective_factor:
            raise ValueError("Effective capacitance factors must be ordered")
        return self
