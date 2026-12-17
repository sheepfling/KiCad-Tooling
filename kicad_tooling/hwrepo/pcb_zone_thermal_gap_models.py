"""Project-authored minimum thermal gaps for identified PCB zones."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, PositiveCount, StrictModel


class PcbZoneThermalGapRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    minimum_gap_nm: PositiveCount
    basis: NonEmptyText


class PcbZoneThermalGapMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneThermalGapRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneThermalGapMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Thermal gap requirements must identify unique zones")
        return self
