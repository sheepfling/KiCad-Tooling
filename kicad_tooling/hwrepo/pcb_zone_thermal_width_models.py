"""Project-authored minimum thermal bridge widths for identified PCB zones."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, PositiveCount, StrictModel


class PcbZoneThermalWidthRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    minimum_width_nm: PositiveCount
    basis: NonEmptyText


class PcbZoneThermalWidthMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneThermalWidthRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneThermalWidthMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Thermal width requirements must identify unique zones")
        return self
