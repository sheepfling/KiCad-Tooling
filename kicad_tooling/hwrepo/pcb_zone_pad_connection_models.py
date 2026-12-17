"""Reviewed per-zone pad connection modes."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, StrictModel

ZonePadConnectionMode = Literal["thermal", "solid", "none", "tht_thermal"]


class PcbZonePadConnectionRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    mode: ZonePadConnectionMode
    basis: NonEmptyText


class PcbZonePadConnectionMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZonePadConnectionRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZonePadConnectionMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Pad connection requirements must identify unique zones")
        return self
