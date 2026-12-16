"""Reviewed capacitance bounds for ideal series voltage sharing."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, Identifier, NonEmptyText, StrictModel


class SeriesCapacitorMember(StrictModel):
    """Effective capacitance bounds for one voltage-rating requirement."""

    requirement_id: Identifier
    minimum_capacitance_f: ElectricalPositive
    maximum_capacitance_f: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_bounds(self) -> "SeriesCapacitorMember":
        if self.minimum_capacitance_f > self.maximum_capacitance_f:
            raise ValueError("Minimum capacitance cannot exceed maximum capacitance")
        return self


class SeriesCapacitorSharing(StrictModel):
    """Ordered ideal series stack with a reviewed maximum applied voltage."""

    id: Identifier
    members: Annotated[tuple[SeriesCapacitorMember, ...], Field(min_length=2)]
    maximum_stack_voltage_v: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def unique_members(self) -> "SeriesCapacitorSharing":
        ids = [member.requirement_id.casefold() for member in self.members]
        if len(set(ids)) != len(ids):
            raise ValueError("Series capacitor members must be unique")
        return self
