"""Reviewed capacitor endurance rating and service requirements."""

from pydantic import model_validator

from .component_power_derating_models import TemperatureC
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorEnduranceScope(StrictModel):
    """A reviewed endurance bound over a closed component temperature range."""

    minimum_component_c: TemperatureC
    minimum_rated_c: TemperatureC
    maximum_rated_c: TemperatureC
    required_service_h: ElectricalPositive
    minimum_rated_endurance_h: ElectricalPositive
    service_basis: NonEmptyText
    rating_basis: NonEmptyText
    conditions_basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_rating(self) -> "CapacitorEnduranceScope":
        if self.minimum_rated_c > self.maximum_rated_c:
            raise ValueError("Endurance rating temperature bounds must be ordered")
        return self
