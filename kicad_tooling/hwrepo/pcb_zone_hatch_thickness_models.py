"""Project-authored minimum hatch thicknesses for identified PCB zones."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, PositiveCount, StrictModel


class PcbZoneHatchThicknessRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    minimum_thickness_nm: PositiveCount
    basis: NonEmptyText


class PcbZoneHatchThicknessMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneHatchThicknessRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneHatchThicknessMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Hatch thickness requirements must identify unique zones")
        return self
