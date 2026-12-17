"""Project-authored hatch smoothing levels for identified PCB zones."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, StrictModel
from .pcb_zone_hatch_smoothing_source import HatchSmoothingLevel


class PcbZoneHatchSmoothingRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    level: HatchSmoothingLevel
    basis: NonEmptyText


class PcbZoneHatchSmoothingMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneHatchSmoothingRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneHatchSmoothingMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Hatch smoothing level requirements must identify unique zones")
        return self
