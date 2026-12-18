"""Reviewed connector current derating by loaded-contact count and ambient."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, Identifier, NonEmptyText, StrictModel

FiniteTemperature = Annotated[float, Field(ge=-273.15, allow_inf_nan=False)]


class ConnectorLoadedContactLimit(StrictModel):
    """A source-rated per-contact bound for a closed count and temperature range."""

    minimum_loaded_contacts: Annotated[int, Field(ge=1)]
    maximum_loaded_contacts: Annotated[int, Field(ge=1)]
    minimum_ambient_c: FiniteTemperature
    maximum_ambient_c: FiniteTemperature
    allowable_current_per_contact_a: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_bounds(self) -> "ConnectorLoadedContactLimit":
        if self.minimum_loaded_contacts > self.maximum_loaded_contacts:
            raise ValueError("Loaded-contact count bounds must be ordered")
        if self.minimum_ambient_c > self.maximum_ambient_c:
            raise ValueError("Ambient bounds must be ordered")
        return self


class ConnectorLoadedContactPopulation(StrictModel):
    """An explicitly reviewed simultaneous population and its applicable limits."""

    id: Identifier
    contact_ids: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    minimum_ambient_c: FiniteTemperature
    maximum_ambient_c: FiniteTemperature
    limits: Annotated[tuple[ConnectorLoadedContactLimit, ...], Field(min_length=1)]
    population_basis: NonEmptyText
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)] = 1.0

    @model_validator(mode="after")
    def ordered_population(self) -> "ConnectorLoadedContactPopulation":
        if self.minimum_ambient_c > self.maximum_ambient_c:
            raise ValueError("Population ambient bounds must be ordered")
        if len({id_.casefold() for id_ in self.contact_ids}) != len(self.contact_ids):
            raise ValueError("Loaded contact IDs must be unique")
        return self
