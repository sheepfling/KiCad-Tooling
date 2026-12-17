"""Project-authored minimum copper clearances for identified PCB zones."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, PositiveCount, StrictModel


class PcbZoneClearanceRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    minimum_clearance_nm: PositiveCount
    basis: NonEmptyText


class PcbZoneClearanceMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneClearanceRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneClearanceMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Copper clearance requirements must identify unique zones")
        return self
