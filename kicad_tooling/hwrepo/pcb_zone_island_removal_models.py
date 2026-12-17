"""Reviewed per-zone island removal modes."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, StrictModel

ZoneIslandRemovalMode = Literal["always", "never", "area"]


class PcbZoneIslandRemovalRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    mode: ZoneIslandRemovalMode
    basis: NonEmptyText


class PcbZoneIslandRemovalMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneIslandRemovalRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneIslandRemovalMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Island removal requirements must identify unique zones")
        return self
