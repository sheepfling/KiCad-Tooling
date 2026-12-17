"""Reviewed minimum areas for KiCad area-based zone hatch hole area."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, PositiveCount, StrictModel


class PcbZoneHatchHoleAreaRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    minimum_area_nm2: PositiveCount
    basis: NonEmptyText


class PcbZoneHatchHoleAreaMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneHatchHoleAreaRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneHatchHoleAreaMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Hatch hole area requirements must identify unique zones")
        return self
