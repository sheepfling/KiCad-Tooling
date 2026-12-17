"""Reviewed zone fill modes."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, StrictModel

ZoneFillMode = Literal["polygons", "hatch"]


class PcbZoneFillModeRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    mode: ZoneFillMode
    basis: NonEmptyText


class PcbZoneFillModeMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneFillModeRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneFillModeMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Fill mode requirements must identify unique zones")
        return self
