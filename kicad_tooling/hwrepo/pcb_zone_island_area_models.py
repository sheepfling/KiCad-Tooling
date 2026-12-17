"""Reviewed minimum areas for KiCad area-based zone island removal."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, PositiveCount, StrictModel


class PcbZoneIslandAreaRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    minimum_area_nm2: PositiveCount
    basis: NonEmptyText


class PcbZoneIslandAreaMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneIslandAreaRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneIslandAreaMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Island area requirements must identify unique zones")
        return self
