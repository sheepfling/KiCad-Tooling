"""Project-authored hatch smoothing values for identified PCB zones."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, StrictModel


class PcbZoneHatchSmoothingValueRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    value_ppm: Annotated[int, Field(strict=True, ge=0, le=1_000_000)]
    basis: NonEmptyText


class PcbZoneHatchSmoothingValueMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneHatchSmoothingValueRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneHatchSmoothingValueMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Hatch smoothing value requirements must identify unique zones")
        return self
