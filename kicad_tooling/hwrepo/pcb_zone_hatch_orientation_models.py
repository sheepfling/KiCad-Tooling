"""Project-authored hatch orientations for identified PCB zones."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, StrictModel


class PcbZoneHatchOrientationRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    orientation_udeg: Annotated[int, Field(strict=True, ge=0, lt=360_000_000)]
    basis: NonEmptyText


class PcbZoneHatchOrientationMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneHatchOrientationRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneHatchOrientationMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Hatch orientation requirements must identify unique zones")
        return self
