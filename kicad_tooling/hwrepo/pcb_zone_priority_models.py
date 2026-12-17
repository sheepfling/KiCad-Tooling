"""Project-authored zone priority requirements."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, StrictModel

ZonePriority = Annotated[int, Field(strict=True, ge=0)]


class PcbZonePriorityRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    priority: ZonePriority
    basis: NonEmptyText


class PcbZonePriorityMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZonePriorityRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZonePriorityMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Priority requirements must identify unique zones")
        return self
